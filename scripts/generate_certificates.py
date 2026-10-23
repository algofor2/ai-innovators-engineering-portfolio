"""Present user-supplied credential links without inventing inaccessible documents."""
import hashlib
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlparse
from common import ROOT, read
from presentation import presenter


def validate_documents(data):
    if data.get('schema_version')!=1 or not isinstance(data.get('documents'),list):
        raise ValueError('Unsupported credential registry')
    seen=set()
    for doc in data['documents']:
        if doc['contributor'] not in ('alperen','mustafa') or doc['contributor'] in seen:
            raise ValueError('Credential links require distinct known contributors')
        seen.add(doc['contributor'])
        url=urlparse(doc['source_url'])
        if url.scheme!='https' or url.netloc!='www.linkedin.com' or not url.path.startswith('/in/'):
            raise ValueError('Expected the user-supplied LinkedIn source')
        if doc.get('verified') is not False:
            raise ValueError('Linked credential contents have not been verified')
        image=doc.get('preview_image')
        if image:
            target=(ROOT/'docs'/image).resolve()
            if not target.is_relative_to((ROOT/'docs/assets').resolve()) or not target.is_file() or target.suffix.lower() not in ('.png','.jpg','.jpeg','.webp'):
                raise ValueError('Preview must be an existing local document image inside docs/assets')
            if doc.get('preview_reuse_approved') is not True:
                raise ValueError('Preview reuse must be approved')
            if doc.get('preview_sha256') != hashlib.sha256(target.read_bytes()).hexdigest():
                raise ValueError('Certificate preview fingerprint mismatch')
            if doc.get('content_inspected') is not True or not doc.get('content_basis'):
                raise ValueError('Document metadata requires an inspected source image')
            for field in ('certificate_recipient','certificate_title','issuer','issue_date','program_period'):
                if not isinstance(doc.get(field),str) or not doc[field].strip():
                    raise ValueError('Missing inspected certificate field: '+field)
            date.fromisoformat(doc['issue_date'])
    return True


def render_documents(data, identity=None):
    validate_documents(data)
    identity=identity or presenter()
    cards=[]
    for doc in data['documents']:
        if identity['key']!='joint' and doc['contributor']!=identity['key']:
            continue
        if doc.get('preview_image'):
            image_url='../'+escape(doc['preview_image'],quote=True)
            media=f'<a class="credential-preview" href="{image_url}" target="_blank" rel="noopener" aria-label="Open {escape(doc["display_name"])} certificate at full size"><img src="{image_url}" alt="Certificate of Completion for {escape(doc["certificate_recipient"])} — AI Innovators Internship Program, Summer 2026" loading="lazy"/><span>View full-size certificate ↗</span></a>'
            metadata='<dl class="credential-metadata">'+''.join(f'<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>' for label,value in [('Recipient',doc['certificate_recipient']),('Program',doc['certificate_title']),('Issuer as printed',doc['issuer']),('Program period',doc['program_period']),('Certificate date',date.fromisoformat(doc['issue_date']).strftime('%d %B %Y'))])+'</dl>'
            status='Original image supplied by the user · Text visually inspected · Independent issuer authentication not performed.'
        else:
            media='<div class="credential-unavailable"><strong>Document preview unavailable</strong><span>LinkedIn sign-in required</span></div>'
            metadata='<p>Document title, issuer and dates: pending inspection.</p>'
            status='Linked source supplied by the user; document contents await inspection.'
        cards.append(f'<section class="credential-card" id="{doc["contributor"]}"><p class="credential-person">{escape(doc["display_name"])}</p>{media}<h2>{escape(doc["label"])}</h2>{metadata}<a class="credential-open" href="{escape(doc["source_url"],quote=True)}" target="_blank" rel="noopener noreferrer">Open LinkedIn source ↗</a><p class="credential-status">{escape(status)}</p></section>')
    return '''---
hide:
  - toc
---
# Certificates

**AI Innovators Internship Program · Summer 2026**

Completion certificates supplied by **Alperen Sümeroğlu** and **Mustafa Şenoğlu**. Select an image to read the original at full size. Both certificates are dated **17 August 2026**.

<div class="credential-grid">'''+''.join(cards)+'''</div>

## Document provenance

The original images were supplied by the user on **23 October 2026** and copied without modification. The recipient, program name, printed issuer and certificate date were transcribed from these images. Mustafa’s certificate names **Muhammet Mustafa Şenoğlu**; his portfolio display name remains **Mustafa Şenoğlu**, as requested.

The documents describe completion of the **AI Innovators Internship Program during Summer 2026**. They do not specify individual start/end dates, a formal employment title, daily tasks, project ownership or performance improvements. LinkedIn source links are retained and may require sign-in. Independent issuer authentication has not been performed.

[Return to technical work](index.md) · [Daily journal](timeline.md)
'''


def generate():
    (ROOT/'docs/certificates.md').write_text(render_documents(read('portfolio/certificates.json')))
    print('Generated certificate previews, inspected document metadata and LinkedIn source links.')


if __name__=='__main__': generate()
