"""Safe visual email/social mockups, image inputs and resolved test links."""
import base64
from html import escape
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urlsplit,urlunsplit,parse_qsl,urlencode,quote
from PIL import Image
import streamlit as st

ROOT=Path(__file__).parent


def safe_https(value):
    try:
        p=urlsplit(value)
        return p.scheme=='https' and bool(p.hostname) and not p.username and not p.password
    except ValueError:return False


def uploaded_image(data):
    if len(data)>8*1024*1024:raise ValueError('Choose an image smaller than 8 MB.')
    try:
        with Image.open(BytesIO(data)) as picture:
            mime={'PNG':'image/png','JPEG':'image/jpeg','WEBP':'image/webp'}.get(picture.format)
            if not mime:raise ValueError('Use a PNG, JPEG or WebP image.')
            picture.verify()
    except (OSError,Image.DecompressionBombError) as exc:raise ValueError('This file could not be read as a supported image.') from exc
    return 'data:'+mime+';base64,'+base64.b64encode(data).decode()


@st.cache_data(max_entries=4)
def demo_image(path):
    return 'data:image/png;base64,'+base64.b64encode(Path(path).read_bytes()).decode()


def image_source(entry,draft):
    raw=draft.get('image_data','')
    if raw:
        try:return uploaded_image(base64.b64decode(raw.split(',',1)[1],validate=True))
        except (ValueError,IndexError):raise ValueError('The saved image could not be verified.')
    if draft.get('image_url'):
        if not safe_https(draft['image_url']):raise ValueError('Use a direct HTTPS image URL.')
        return draft['image_url']
    legacy=draft.get('creative_url','')
    if safe_https(legacy) and Path(urlsplit(legacy).path).suffix.lower() in ['.png','.jpg','.jpeg','.webp']:return legacy
    illustrative=ROOT/'assets'/'portugal-coastal-illustrative.png'
    if entry.get('synthetic') and entry.get('product_ids')==['P07'] and illustrative.exists():return demo_image(str(illustrative))
    return ''


def resolve_test_link(template,entry,first_name='Alex',tracking=False):
    if not template:return ''
    values={'product_id':','.join(entry['product_ids']),'campaign_id':entry.get('campaign_id') or 'always-on',
            'channel':entry['channel'].lower().replace(' ','-'),'date':entry['date'],
            'region':entry.get('market','US'),'first_name':first_name}
    def replace(match):
        key=match.group(1) or match.group(2)
        if key not in values:raise ValueError('Unknown link token: '+key)
        return quote(str(values[key]),safe='')
    url=re.sub(r'\{\{(\w+)\}\}|\{(\w+)\}',replace,template.strip())
    if '{' in url or '}' in url or not safe_https(url):raise ValueError('Use an HTTPS link with supported dynamic tokens.')
    if tracking:
        p=urlsplit(url)
        medium={'Email':'email','Paid search':'cpc','Paid social':'paid_social','Display advertising':'display'}.get(entry['channel'],'social')
        tags=dict(utm_source=values['channel'],utm_medium=medium,utm_campaign=values['campaign_id'])
        query=[(key,value) for key,value in parse_qsl(p.query,keep_blank_values=True) if key not in tags]+list(tags.items())
        url=urlunsplit((p.scheme,p.netloc,p.path,urlencode(query),p.fragment))
    return url


def preview_html(entry,draft,brand='Your company',layout=None,mobile=False):
    layout=layout or ('Email' if entry['channel']=='Email' else 'Social post')
    image=image_source(entry,draft)
    target=resolve_test_link(draft.get('url_template') or draft.get('url',''),entry,draft.get('test_name','Alex'),draft.get('tracking',False))
    title=escape(draft.get('headline') or draft.get('title',''));body='<br>'.join(escape(draft.get('body','')).splitlines())
    preview=escape(draft.get('preview',''));name=escape(brand);cta=escape(draft.get('cta') or 'Learn more')
    width=360 if mobile else 640 if layout=='Email' else 480
    picture=('<img src="'+escape(image,quote=True)+'" alt="'+escape(draft.get('image_alt') or entry['topic'],quote=True)+'" style="display:block;width:100%;max-height:340px;object-fit:cover;border:0">') if image else '<div style="padding:64px 24px;text-align:center;background:#dcebf5;color:#456278">Add a product image to complete the design</div>'
    button=('<a href="'+escape(target,quote=True)+'" target="_blank" rel="noopener noreferrer" style="display:inline-block;background:#701f3e;color:white;text-decoration:none;padding:14px 24px;border-radius:6px;font-weight:700">'+cta+'</a>') if target else '<span style="display:inline-block;background:#e3e8ee;color:#627080;padding:14px 24px;border-radius:6px">Add a destination link</span>'
    if layout=='Email':
        cards=''.join('<div style="padding:20px;margin-bottom:12px;border:1px solid #dce4eb;border-radius:10px;background:#f8fafc"><h3 style="margin:0 0 8px;font-size:19px;color:#26394a">'+escape(p.get('name',''))+'</h3><p style="margin:0;line-height:1.6;font-size:14px">'+escape(p.get('details',''))+'</p></div>' for p in draft.get('product_cards',[]))
        selection=('<tr><td style="padding:0 28px 28px"><h2 style="font-size:20px;margin:0 0 16px">In this collection</h2>'+cards+'</td></tr>') if cards else ''
        content=f'''<table role="presentation" style="border-collapse:collapse;width:100%;background:white"><tr><td style="padding:22px 28px;font-weight:800;color:#701f3e;border-bottom:1px solid #e3e9ee">{name}</td></tr><tr><td style="padding:24px 28px"><div style="font-size:12px;color:#617482;margin-bottom:12px">{preview}</div><h1 style="font-size:29px;line-height:1.22;margin:0;color:#26394a">{title}</h1></td></tr><tr><td>{picture}</td></tr><tr><td style="padding:26px 28px"><p style="line-height:1.7;margin:0 0 24px">{body}</p>{button}</td></tr><tr><td style="padding:20px 28px;background:#f5f7f9;font-size:11px;line-height:1.6;color:#627080">{name}<br>{escape(draft.get('footer') or 'Design preview · Add your company address and unsubscribe details before sending.')}</td></tr></table>'''
        content=content.replace('<tr><td style="padding:20px 28px;background:',selection+'<tr><td style="padding:20px 28px;background:')
    else:
        sponsored='<span style="font-size:11px;color:#647785">Sponsored</span>' if entry['channel'] in ('Paid social','Display advertising','Paid search') else ''
        content=f'''<div style="padding:18px;display:flex;align-items:center;gap:10px;background:white"><div style="background:#701f3e;color:white;border-radius:50%;width:34px;height:34px;display:grid;place-items:center;font-weight:800">{escape(brand[:1])}</div><div><strong>{name}</strong><br>{sponsored}</div></div>{picture}<div style="padding:18px 22px 22px;background:white"><h2 style="font-size:21px;line-height:1.3;margin:0 0 14px">{title}</h2><p style="line-height:1.7;margin:0 0 22px">{body}</p>{button}</div>'''
    return f'<div style="max-width:{width}px;width:100%;margin:0 auto 14px;border:1px solid #d5e0e8;border-radius:12px;overflow:hidden;font-family:Arial,sans-serif;color:#26394a;background:white">{content}</div>'


def render_preview(entry,draft,brand='Your company',key='asset'):
    layout=st.segmented_control('Design layout',['Email','Social post'],default='Email' if entry['channel']=='Email' else 'Social post',key=key+'_layout')
    screen=st.segmented_control('Preview width',['Desktop','Mobile'],default='Desktop',key=key+'_screen')
    try:
        st.html(preview_html(entry,draft,brand,layout,screen=='Mobile'))
        target=resolve_test_link(draft.get('url_template') or draft.get('url',''),entry,draft.get('test_name','Alex'),draft.get('tracking',False))
        if target:
            with st.expander('Where the button takes readers',icon=':material/link:'):
                st.code(target,language=None)
                st.link_button('Open destination page',target)
        if entry.get('synthetic') and entry.get('product_ids')==['P07'] and not draft.get('image_url') and not draft.get('image_data'):
            st.caption('AI-generated illustrative Portugal image · Replace with your own approved photography.')
    except ValueError as exc:st.error(str(exc))


def render_proposal_design(store,entry,products):
    from campaign_assets import eligible_proposal
    ready=eligible_proposal(entry,store)
    st.caption('Approve this proposal to start designing its campaign in step 4, Create content.' if not ready else 'Your proposal is ready for design. Copy, images and links are edited in Creative.')
    if st.button('Go to design',icon=':material/palette:',type='primary',disabled=not ready,key='design_'+entry['id']):
        st.session_state['creative_proposal']=entry['id']
        st.session_state['next_step' if entry.get('synthetic') else 'company_next']='4 · Campaign assets'
        st.rerun()
