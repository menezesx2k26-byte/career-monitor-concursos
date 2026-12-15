"""Per-page extraction receipts; text is never equivalent to legal review."""
import hashlib
from io import BytesIO
from pypdf import PdfReader
MAX_BYTES=40*1024*1024
def extract_pdf(body:bytes,content_type:str,url:str)->dict:
    r={"url":url,"sha256":hashlib.sha256(body).hexdigest(),"size":len(body),"pages_total":0,"pages":[],"pages_extracted":0,"extraction_complete":False,"errors":[],"signature_manifest":False,"signature_verified":False,"visual_review_required":[],"page_visual_observations":[]}
    if not body.startswith(b"%PDF-") or content_type.split(";")[0].strip().lower()!="application/pdf" or len(body)>MAX_BYTES:
        r["errors"].append("invalid MIME, magic or size");return r
    try:
        reader=PdfReader(BytesIO(body));r["pages_total"]=len(reader.pages)
        for i in range(r["pages_total"]):
            obs = dict(page=i+1, image_digests=[], image_error=True, text_chars=0)
            r["page_visual_observations"].append(obs)
            try:
                page=reader.pages[i]
                try:
                    for image in page.images:
                        obs["image_digests"].append(hashlib.sha256(image.data).hexdigest())
                    obs["image_error"] = False
                except Exception:
                    pass  # Unreadable image inventory requires manual review.
                text=page.extract_text() or ""
                obs["text_chars"] = len(text)
                status="TEXT" if text.strip() else "NEEDS_VISUAL"
                if "manifesto" in text.lower() and "assinatura" in text.lower():r["signature_manifest"]=True
                r["pages"].append({"page":i+1,"text":text,"status":status})
                if status=="TEXT":r["pages_extracted"]+=1
                else:r["errors"].append(f"page {i+1}: visual required")
            except Exception as e:
                r["pages"].append({"page":i+1,"text":"","status":"ERROR"})
                r["errors"].append(f"page {i+1}: {type(e).__name__}")
            if obs["image_error"] or obs["image_digests"] or r["pages"][-1]["status"] != "TEXT":
                r["visual_review_required"].append(i+1)
    except Exception as e:r["errors"].append(type(e).__name__)
    r["extraction_complete"]=bool(r["pages_total"]) and r["pages_extracted"]==r["pages_total"] and not r["errors"]
    return r
