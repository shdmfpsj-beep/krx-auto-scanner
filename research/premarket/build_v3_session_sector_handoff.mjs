// Read-only. Inputs must be verified artifacts from the same session.
// node build_v3_session_sector_handoff.mjs CLASSIFICATION SECTOR WATCH_FOCUS OUT
import {readFileSync,writeFileSync} from "node:fs";
function build(d,s,f){
 const asof=d.asof;
 const check=(ok,msg)=>{if(!ok)throw new Error(msg)};
 check(typeof asof==="string"&&/^\d{8}$/.test(asof)&&asof===s.asof&&asof===f.asof,"session mismatch");
 check(/^[a-f0-9]{64}$/.test(d.source_sha256)&&f.raw_sha256===d.source_sha256&&f.observation_only===true,"source mismatch");
 check(d.trade_approved===false&&d.delivery_authorized===false&&s.trade_approved===false&&s.delivery_authorized===false,"non-research input");
 check(d.regular_session_certified===true&&d.session_export?.day===asof&&s.session?.day===asof&&
   ["csv","receipt"].every(k=>/^[a-f0-9]{64}$/.test(d.session_export[k])&&d.session_export[k]===s.session[k]),"session receipt mismatch");
 const seen=new Set();
 const candidates=new Map(d.candidate_disposition.map(x=>[x.code,x]));
 check(candidates.size===d.candidate_disposition.length,"duplicate classification");
 const rows=[];
 for(const c of d.candidate_disposition){
   const peer=s.peers[c.code]; const verified=peer?.relative?.coverage==="VERIFIED_DATED_ROSTER";
   const business=c.source_growth?.business;
   if(!verified&&!business) continue;
   rows.push({code:c.code,bucket:c.bucket,krx_industry:s.industry[c.code]??null,
       peer_coverage:verified?"VERIFIED_DATED_ROSTER":"UNVERIFIED",
       multi_window_leading:verified?(peer.peer_only?.leading??null):null,
       five_day_only:verified?(peer.peer_only?.leading_5_only??null):null,
       business_description:business||null, prior_filing_link:business?c.source_growth.source_url??null:null,
       business_relationship_verified:c.sector_relationship==="VERIFIED",
       existing_ranking_sector_points:c.ranking_score?.components?.sector??null});
 }
 const focus=f.rows.map(x=>{
    const c=candidates.get(x.code);
    check(c?.bucket==="WATCH"&&c.close===x.latest_bar.close&&!seen.has(x.code),"focus row mismatch");
    seen.add(x.code);
    return {code:x.code,name:c.name,engine_direction:x.existing_diagnostics.direction,engine_state:x.existing_diagnostics.state,
      technical_scope:x.existing_diagnostics.technical_scope,recovery_compression:x.recovery_compression,
      lows_by_5_sessions:x.lows_by_5_sessions,observation_support:x.existing_diagnostics.support,
      observation_resistance:x.existing_diagnostics.resistance,existing_band:c.band??null,
      existing_price_state:c.price_state,reference_is_trade_plan:false};
 });
 const count=(fn)=>rows.filter(fn).length;
 return {schema:"DOTS_V3_SESSION_SECTOR_HANDOFF_V1",asof,source_sha256:d.source_sha256,
   session_receipt_sha256:d.session_export.receipt,classification:d.decision,
   weights_changed:false,score_generated:false,delivery_authorized:false,trade_approved:false,
   watch_count:d.watch.length,missing_formal_band:d.watch.filter(x=>x.reasons.includes("NO_CONFIRMED_ENTRY_BAND")).length,
   peer_coverage_count:count(x=>x.peer_coverage==="VERIFIED_DATED_ROSTER"),
   multi_window_leading_count:count(x=>x.multi_window_leading===true),five_day_only_count:count(x=>x.five_day_only===true),
   business_notes_count:count(x=>x.business_description!==null),official_sector_certified:d.official_sector_certified===true,
   existing_ranking_sector_count:count(x=>x.existing_ranking_sector_points!==null),focus,rows};
}
const files=process.argv.slice(2);
if(files.length!==4) throw new Error("expected CLASSIFICATION SECTOR WATCH_FOCUS OUT");
const args=files.slice(0,3).map(p=>JSON.parse(readFileSync(p,"utf8")));
writeFileSync(files[3],JSON.stringify(build(...args))+"\n");
