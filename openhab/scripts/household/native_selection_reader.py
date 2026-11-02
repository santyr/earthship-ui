"""Fresh, read-only native ExecStart queries without a subprocess per point.

Uses the system libsystemd sd-bus API. No selection value is cached and no
property setter, unit action, subscription or equipment operation is exposed.
"""
from ctypes import CDLL,POINTER,byref,c_char,c_char_p,c_int,c_uint64,c_void_p
from pathlib import Path
import re

DESTINATION=b'org.freedesktop.systemd1'
UNIT_PATH=b'/org/freedesktop/systemd1/unit/thermal_2dprovisional_2dforecast_2eservice'
INTERFACE=b'org.freedesktop.systemd1.Service'
COMMAND_SIGNATURE=b'sasbttttuii'


def native_selection(commands):
    if not isinstance(commands,list) or len(commands)!=1:raise ValueError('one native ExecStart command required')
    argv=commands[0]
    if (not isinstance(argv,list) or not 1<=len(argv)<=128 or
            any(not isinstance(s,str) or not 1<=len(s.encode())<=4096 or '\x00' in s for s in argv) or
            sum(len(s.encode()) for s in argv)>32768 or
            argv.count('--stage')!=1 or argv.count('--deployment-sha256')!=1):
        raise ValueError('bounded original native command required')
    i=argv.index('--stage')
    if (i+3>=len(argv) or argv[i+2]!='--deployment-sha256' or
            not Path(argv[i+1]).is_absolute() or re.fullmatch('[a-f0-9]{64}',argv[i+3]) is None):
        raise ValueError('one original native deployment selection required')
    return dict(stage=argv[i+1],deployment_sha256=argv[i+3])


def _success(value):
    if value<0:raise ValueError('native systemd property read refused')
    return value


class NativeSelectionReader:
    """One synchronous user-bus connection, with a fresh property call per read."""
    def __init__(self,*,expected=None):
        self._bus=c_void_p();self._lib=None;self._failure=None
        self._expected=None if expected is None else dict(expected)

    def __enter__(self):
        if self._lib is not None:raise ValueError('one native selection connection required')
        lib=CDLL('libsystemd.so.0');self._lib=lib
        signatures={
            'sd_bus_open_user':([POINTER(c_void_p)],c_int),
            'sd_bus_set_method_call_timeout':([c_void_p,c_uint64],c_int),
            'sd_bus_get_property':([c_void_p,c_char_p,c_char_p,c_char_p,c_char_p,c_void_p,POINTER(c_void_p),c_char_p],c_int),
            'sd_bus_message_enter_container':([c_void_p,c_char,c_char_p],c_int),
            'sd_bus_message_exit_container':([c_void_p],c_int),
            'sd_bus_message_read_basic':([c_void_p,c_char,c_void_p],c_int),
            'sd_bus_message_skip':([c_void_p,c_char_p],c_int),
            'sd_bus_message_unref':([c_void_p],c_void_p),
            'sd_bus_flush_close_unref':([c_void_p],c_void_p),
        }
        try:
            for name,(args,result) in signatures.items():
                fn=getattr(lib,name);fn.argtypes=args;fn.restype=result
            _success(lib.sd_bus_open_user(byref(self._bus)))
            # Preserve the original systemctl query's ten-second timeout.
            _success(lib.sd_bus_set_method_call_timeout(self._bus,10_000_000))
            return self
        except BaseException:
            self.close();raise

    def close(self):
        if self._bus.value:
            self._lib.sd_bus_flush_close_unref(self._bus);self._bus=c_void_p()

    def __exit__(self,*args):self.close()

    def __call__(self):
        if self._failure is not None:raise self._failure
        try:
            selected=native_selection(self._commands())
            if self._expected is not None and selected!=self._expected:raise ValueError('selected source-only owner changed')
            return selected
        except Exception as error:
            self._failure=error;raise

    def _commands(self):
        if not self._bus.value:raise ValueError('open native selection connection required')
        lib=self._lib;reply=c_void_p()
        def enter(kind,contents):return _success(lib.sd_bus_message_enter_container(reply,kind,contents))
        def leave():
            if _success(lib.sd_bus_message_exit_container(reply))!=1:raise ValueError('complete native property container required')
        def text():
            value=c_char_p();result=_success(lib.sd_bus_message_read_basic(reply,b's',byref(value)))
            if not result:return None
            if value.value is None or len(value.value)>4096:raise ValueError('bounded native command string required')
            return value.value.decode('utf-8')
        try:
            _success(lib.sd_bus_get_property(self._bus,DESTINATION,UNIT_PATH,INTERFACE,b'ExecStart',None,byref(reply),b'a(sasbttttuii)'))
            if enter(b'a',b'(sasbttttuii)')!=1:raise ValueError('native command array required')
            commands=[]
            while enter(b'r',COMMAND_SIGNATURE):
                if commands:raise ValueError('one native ExecStart command required')
                if text() is None or enter(b'a',b's')!=1:raise ValueError('native executable and argument array required')
                argv=[]
                while True:
                    value=text()
                    if value is None:break
                    if len(argv)>=128:raise ValueError('bounded native command arguments required')
                    argv.append(value)
                leave()
                if _success(lib.sd_bus_message_skip(reply,b'bttttuii'))!=1:raise ValueError('complete native command metadata required')
                leave();commands.append(argv)
            leave();return commands
        finally:
            if reply.value:lib.sd_bus_message_unref(reply)
