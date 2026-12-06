export function adviceAge(evaluatedAt,nowMs){
 const minutes=Math.max(0,Math.floor((nowMs-Date.parse(evaluatedAt))/60000));
 if(minutes<1)return 'just now';
 if(minutes<60)return `${minutes} min ago`;
 const hours=Math.floor(minutes/60);return `${hours}h ${minutes%60}m ago`;
}
