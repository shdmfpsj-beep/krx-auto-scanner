"""Source-to-company proof binding, not a crawler or automatic truth verifier.

An authenticated independent reviewer (not the AI that made the claim) must
supply the semantic review. Original and issuer evidence bytes must already
be archived before cutoff. No headline-only or date-only promotion.
"""
import hashlib
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit
from global_catalyst_v2 import assessment_row,digest,instant,require,safe_url

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip=0;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):self.skip+=1
    def handle_endtag(self,tag):
        if tag in ("script","style") and self.skip:self.skip-=1
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)


def normal(s):return " ".join(s.split())


def capture_text(capture,raw,cutoff,url):
    require(isinstance(raw,bytes) and 0<len(raw)<=5_000_000,"BODY_LIMIT")
    require(safe_url(capture.get("url"))==safe_url(url) and safe_url(url) and
            capture.get("body_sha256")==digest(raw),"BODY_OR_URL_BINDING")
    seen=instant(capture.get("observed_at"));available=instant(capture.get("available_at"))
    require(seen and available and available<=seen<=cutoff,"CAPTURE_AFTER_CUTOFF")
    codec=capture.get("encoding","utf-8")
    require(codec in {"utf-8","cp949","euc-kr"},"ENCODING")
    text=raw.decode(codec,errors="strict")
    if capture.get("content_type")=="text/html":
        p=Text();p.feed(text);p.close();text=" ".join(p.parts)
    else:require(capture.get("content_type")=="text/plain","UNSUPPORTED_BODY")
    return normal(text),seen,available


def bind(row,original,original_bytes,business,business_bytes,review,cutoff,*,authenticated_reviewer=None):
    """Require separate source-specific excerpt review, no automatic URL execution.
    The independent caller must authenticate reviewer identity outside this code.
    """
    try:
        require(authenticated_reviewer and review.get("reviewer_id")==authenticated_reviewer
                and isinstance(review.get("claimant_id"),str) and review["claimant_id"]
                and authenticated_reviewer!=review["claimant_id"],"REVIEWER_INDEPENDENCE")
        require(review.get("code")==row.get("code") and review.get("event_id")==row.get("event_id") and
                review.get("tag")==row.get("tag") and review.get("priced_in")==row.get("priced_in") and
                review.get("source_body_sha256")==digest(original_bytes) and
                review.get("business_body_sha256")==digest(business_bytes),"REVIEW_BINDING")
        require(review.get("original_claim_confirmed") is True and review.get("business_link_confirmed") is True,"SEMANTIC_REVIEW")
        text,seen,available=capture_text(original,original_bytes,cutoff,row["source_url"])
        company,bseen,_=capture_text(business,business_bytes,cutoff,row["business_source_url"])
        # Issuer proof must be a regulator/exchange source, not a company name
        # guessed from a market news headline.
        host=urlsplit(business["url"]).hostname
        require(host in {"dart.fss.or.kr","opendart.fss.or.kr","kind.krx.co.kr","data.krx.co.kr"},"ISSUER_SOURCE")
        event_excerpt=normal(review["source_excerpt"]);issuer_excerpt=normal(review["business_excerpt"])
        require(8<=len(event_excerpt)<=300 and 8<=len(issuer_excerpt)<=300 and
                event_excerpt in text and issuer_excerpt in company,"EXCERPT_BINDING")
        require(business.get("issuer_code")==row["code"] and review.get("issuer_identifier")==row["code"],"ISSUER_BINDING")
        candidate=dict(row,observed_at=seen.isoformat(),available_at=available.isoformat(),
                       business_observed_at=bseen.isoformat(),original_content_verified=True,business_link_verified=True)
        verdict=assessment_row(candidate,cutoff,row["code"])
        require(verdict["status"]=="ATTESTED_INPUT_NOT_INDEPENDENTLY_AUTHENTICATED","TIME_OR_EVIDENCE_GATE")
        return {"status":"ORIGINAL_BYTES_AND_INDEPENDENT_REVIEW_BOUND","row":candidate,
                "source_body_sha256":digest(original_bytes),"business_body_sha256":digest(business_bytes)}
    except (ValueError,TypeError,KeyError,AttributeError,UnicodeError):
        return {"status":"UNVERIFIED","tag":"UNKNOWN","row":None}
