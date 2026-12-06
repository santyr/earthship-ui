import { atomicSocFreshness } from '../alerts/atomicSoc.js';
import {freshReadingSparkline} from './liveSparkline.js';

// Atomic BMS evidence owns freshness; history is change-only. Place only the
// original receipt and never manufacture a current observation on refresh.
export function freshSocSparkline(rows,rawReceipt,nowMs,currentSoc){
 const unchanged={data:rows,heldUntil:null};
 const receipt=atomicSocFreshness(rawReceipt,nowMs);
 if(!receipt||currentSoc!==receipt.soc)return unchanged;
 const result=freshReadingSparkline(rows,{fresh:true,value:receipt.soc,receivedAt:receipt.recordedAt,expiresAt:receipt.validUntil},nowMs,{allowedUnits:['','%']});
 return result.sourceEndpoint===null?unchanged:result;
}
