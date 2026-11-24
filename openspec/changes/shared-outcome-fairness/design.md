# Outcome-only source selection

Start from deployed d863b83 and carry only the shared queue, monitor callback and affected tests. Preserve publisher/native/UI source selections, original profiles, model artifacts, quotas, schedules and replay roots. Shared attempts remain inside the original allowance. Preview performs no shared writes. Original validation stays intact; 32 bounded receipts cover the existing hourly publication rate.
