"""Versioned asset drafts with separate approval and stale-export protection."""
from datetime import datetime
from io import BytesIO
from urllib.parse import urlsplit
import json
import zipfile
import streamlit as st
from campaign_layer import alignment_issues
from proposal_context import EMAIL_OBJECTIVES
from asset_previews import render_preview, uploaded_image, image_source, resolve_test_link, preview_html


def eligible_proposal(entry,store):
    return entry.get('status')=='Approved' and not entry.get('stale') and (entry.get('channel')!='Email' or entry.get('objective') in EMAIL_OBJECTIVES) and not alignment_issues(entry,store.get('campaign_briefs',[]))


def asset_is_current(asset,entry,store):
    return bool(entry and eligible_proposal(entry,store) and asset.get('proposal_version')==entry['version'])


def create_template(entry,products):
    facts=[p for p in products if p['product_id'] in entry['product_ids']]
    lines=[]
    for product in facts:
        name=product.get('trip_name',product.get('name',''))
        feature=product.get('selling_point') or product.get('description') or ''
        lines.append(name+'\n'+feature.rstrip('.')+'.' if feature else name)
        details=[]
        if product.get('days'):details.append(str(product['days'])+' days')
        if product.get('price_usd') is not None:details.append(f"From USD {product['price_usd']:,.0f} per person")
        if product.get('departure_date'):details.append('Listed departure: '+product['departure_date'])
        if details:lines.append(' · '.join(details))
    if entry.get('offer'):lines.append(entry['offer'])
    if entry.get('terms'):lines.append('Terms: '+entry['terms'])
    cards=[]
    for product in facts:
        details=[]
        if product.get('days'):details.append(str(product['days'])+' days')
        if product.get('price_usd') is not None:details.append(f"USD {product['price_usd']:,.0f} per person")
        if product.get('departure_date'):details.append('Departure '+str(product['departure_date']))
        cards.append(dict(name=product.get('trip_name',product.get('name','')),description=product.get('selling_point') or product.get('description',''),details=' · '.join(details)))
    ai=entry.get('ai')
    if ai and ai.get('body'):
        return dict(title=ai['headline'],headline=ai['headline'],preview=ai.get('preview_text',''),body=ai['body'],product_cards=cards,cta=ai.get('cta') or 'Explore the details',url='',creative_url='',format='AI draft · fact-check before approval')
    return dict(title=entry['topic'],headline=entry['topic'],preview='Explore '+', '.join(p.get('trip_name',p.get('name','')) for p in facts),body='\n\n'.join(lines),product_cards=cards,cta='Explore the details',url='',creative_url='',format='Template draft')


def valid_asset_url(url):
    try:
        parsed=urlsplit(url)
        return parsed.scheme=='https' and bool(parsed.hostname) and not parsed.username and not parsed.password and parsed.hostname not in ('example.com','www.example.com')
    except ValueError:return False


def save_asset(store,entry,draft,reviewed=False,reviewer=None):
    draft=dict(draft)
    if draft.get('url_template'):
        draft['url']=resolve_test_link(draft['url_template'],entry,draft.get('test_name','Alex'),draft.get('tracking',False))
    if draft.get('image_data') or draft.get('image_url'):image_source(entry,draft)
    if not eligible_proposal(entry,store):raise ValueError('Approve the current calendar proposal before creating or approving its creative.')
    if not draft.get('title','').strip() or not draft.get('body','').strip():raise ValueError('Add an asset title and copy.')
    if reviewer and (not reviewed or not valid_asset_url(draft.get('url',''))):
        raise ValueError('Confirm your fact check and provide a real HTTPS destination link before approval.')
    if draft.get('url') and not valid_asset_url(draft['url']):raise ValueError('Use a real HTTPS destination link, without credentials or placeholders.')
    if draft.get('creative_url') and not valid_asset_url(draft['creative_url']):raise ValueError('Use a valid HTTPS creative link.')
    if reviewer and entry['channel'] in ('Paid social','Display advertising') and not draft.get('creative_url'):
        raise ValueError('Add the finished creative link before approving a visual advertisement.')
    assets=store.get('asset_library',[])
    old=next((a for a in assets if a['proposal_id']==entry['id']),None)
    if old and old['proposal_version']!=entry['version'] and not reviewed:
        raise ValueError('The proposal changed. Review the draft against the current plan before saving.')
    asset=dict(draft,id='ASSET-'+entry['id'],proposal_id=entry['id'],proposal_version=entry['version'],channel=entry['channel'],version=(old or {}).get('version',0)+1,status='Approved' if reviewer else 'Draft',approved_by=reviewer or '',approved_at=datetime.now().isoformat(timespec='seconds') if reviewer else '',source_snapshot=dict(entry))
    store.put('asset_library',[a for a in assets if a['proposal_id']!=entry['id']]+[asset])
    history=store.get('asset_history_'+asset['id'],[])
    store.put('asset_history_'+asset['id'],history+[asset])
    return asset


def export_assets(store):
    entries={e['id']:e for e in store.entries()}
    approved=[a for a in store.get('asset_library',[]) if a['status']=='Approved' and asset_is_current(a,entries.get(a['proposal_id']),store)]
    if not approved:raise ValueError('No current, approved creative are available for export.')
    stream=BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('approved-assets.json',json.dumps(approved,indent=2))
        for asset in approved:
            archive.writestr(asset['id']+'.txt',asset['title']+'\n\n'+asset['body']+'\n\n'+asset['cta']+'\n'+asset['url'])
            if asset['channel']=='Email':
                entry=entries[asset['proposal_id']]
                brand=store.get('profile',{}).get('name','Field & Compass' if entry.get('synthetic') else 'Your company')
                archive.writestr(asset['id']+'.html','<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>'+preview_html(entry,asset,brand,'Email')+'</body></html>')
    return stream.getvalue(),len(approved)


def render_assets(store,products):
    st.title(':material/palette: Creative')
    st.caption('Approved plan → Draft creative → Content approval. Nothing is sent, published or activated.')
    entries=store.entries()
    approved=[e for e in entries if eligible_proposal(e,store)]
    assets={a['proposal_id']:a for a in store.get('asset_library',[])}
    all_entries={e['id']:e for e in entries}
    stale=[a for a in assets.values() if not asset_is_current(a,all_entries.get(a['proposal_id']),store)]
    counts=st.columns(3)
    counts[0].metric('To create',sum(e['id'] not in assets for e in approved))
    counts[1].metric('Drafts',sum(a['status']=='Draft' and asset_is_current(a,all_entries.get(a['proposal_id']),store) for a in assets.values()))
    counts[2].metric('Approved creative',sum(a['status']=='Approved' and asset_is_current(a,all_entries.get(a['proposal_id']),store) for a in assets.values()))
    if stale:st.warning(f'{len(stale)} creative drafts need review because their calendar proposal changed or is no longer approved. They cannot be exported.')
    if not approved:
        st.info('Approve a calendar proposal in Plan to start creating its creative.')
        return
    requested=st.session_state.pop('creative_proposal',None)
    if requested in [e['id'] for e in approved]:st.session_state['creative_selection']=requested
    if st.session_state.get('creative_selection') not in [e['id'] for e in approved]:st.session_state.pop('creative_selection',None)
    chosen=st.selectbox('Approved proposal',[e['id'] for e in approved],key='creative_selection',format_func=lambda eid:next(e['date']+' · '+e['channel']+' · '+e['topic'] for e in approved if e['id']==eid))
    entry=next(e for e in approved if e['id']==chosen)
    asset=assets.get(chosen)
    st.markdown('**'+entry['channel']+' · '+entry['topic']+'**')
    st.caption('Audience: '+entry['audience']+' · '+('Needs review' if asset and not asset_is_current(asset,entry,store) else asset['status'] if asset else 'To create'))
    with st.expander('Approved brief and facts'):
        st.write(entry['rationale'])
        for p in products:
            if p['product_id'] in entry['product_ids']:st.write(p)
        if entry.get('offer'):st.write('Offer: '+entry['offer'])
        if entry.get('terms'):st.write('Terms: '+entry['terms'])
        for brief in store.get('campaign_briefs',[]):
            if brief['id'] in entry.get('alignment_ids',[]):
                st.write('Campaign message: '+brief['message'])
                if brief.get('restrictions'):st.write('Campaign restrictions: '+brief['restrictions'])
    draft=st.session_state.get('asset_preview_'+chosen) or asset or create_template(entry,products)
    if st.session_state.get('asset_preview_'+chosen):st.info('Unsaved design preview · These changes have not been content-approved.')
    st.caption('Starts from a labelled template using supplied facts. Review and adapt it for the selected channel; AI copy and design generation are not connected.')
    uploaded=st.file_uploader('Product image (PNG, JPEG or WebP)',type=['png','jpg','jpeg','webp'],key='asset_image_'+chosen)
    image_data=draft.get('image_data','')
    if uploaded:
        try:image_data=uploaded_image(uploaded.getvalue())
        except ValueError as exc:st.error(str(exc))
    with st.form('asset_editor_'+chosen):
        title=st.text_input('Email subject' if entry['channel']=='Email' else 'Headline',draft['title'])
        headline=st.text_input('Headline inside the email',draft.get('headline',draft['title'])) if entry['channel']=='Email' else title
        preview=st.text_input('Preview text / short description',draft.get('preview',''))
        body=st.text_area('Campaign copy',draft['body'],height=180)
        cols=st.columns(2)
        cta=cols[0].text_input('Call to action',draft.get('cta','Learn more'))
        url=cols[1].text_input('Destination link',draft.get('url_template') or draft.get('url',''),placeholder='https://your-company.com/products/{product_id}',help='Dynamic tokens: {product_id}, {campaign_id}, {channel}, {date}, {region}, {first_name}.')
        image_url=st.text_input('Image web address (optional)',draft.get('image_url',''),help='Paste a link to the image itself, or upload a photo above. An uploaded image takes priority.')
        use_uploaded=st.checkbox('Use uploaded image',draft.get('use_uploaded',bool(image_data))) if image_data else False
        image_alt=st.text_input('Image description',draft.get('image_alt',entry['topic']))
        footer=st.text_input('Email footer / legal text (optional)',draft.get('footer',''))
        tracking=st.checkbox('Add campaign tracking tags to the test link',draft.get('tracking',False))
        test_name=st.text_input('Test first name (for links using {first_name})',draft.get('test_name','Alex'))
        creative=st.text_input('Creative file or design link (optional)',draft.get('creative_url',''),help='Link to the finished image, video or design. Required to approve visual advertising.')
        accounts=[a for a in store.get('company_channels',[]) if a.get('active',True)]
        account_ids=['']+[a['id'] for a in accounts]
        account=st.selectbox('Company account (optional)',account_ids,index=account_ids.index(draft.get('account_id','')) if draft.get('account_id','') in account_ids else 0,format_func=lambda aid:next((a['name']+' · '+a['platform'] for a in accounts if a['id']==aid),'Choose later'))
        reviewed=st.checkbox('I have reviewed the copy, facts, rights, links and channel requirements')
        reviewer=st.text_input('Content reviewer name')
        update_preview=st.form_submit_button('Update design preview')
        save=st.form_submit_button('Save draft')
        approve=st.form_submit_button('Approve creative')
        values=dict(title=title,headline=headline,product_cards=draft.get('product_cards',[]),preview=preview,body=body,cta=cta,url_template=url,url=url,image_url=image_url,image_data=image_data if use_uploaded else '',use_uploaded=use_uploaded,image_alt=image_alt,footer=footer,tracking=tracking,test_name=test_name,creative_url=creative,account_id=account,format='Edited template')
        if update_preview:
            st.session_state['asset_preview_'+chosen]=values
            st.rerun()
        if save or approve:
            try:
                if approve and not reviewer.strip():raise ValueError('Enter a reviewer name to approve the asset.')
                save_asset(store,entry,values,reviewed=reviewed,reviewer=reviewer.strip() if approve else None)
                st.session_state.pop('asset_preview_'+chosen,None)
                st.rerun()
            except ValueError as exc:st.error(str(exc))
    st.subheader('Design preview')
    st.caption('Click buttons to open the resolved test destination. Updating the preview does not save or approve the asset.')
    brand=store.get('profile',{}).get('name','Field & Compass' if entry.get('synthetic') else 'Your company')
    visual=dict(draft,image_data=image_data if draft.get('use_uploaded',bool(image_data)) else '')
    render_preview(entry,visual,brand,key='asset_'+chosen)
    if asset:
        with st.expander('Creative versions and approvals'):st.json(store.get('asset_history_'+asset['id'],[]))
    try:
        bundle,count=export_assets(store)
        st.download_button(f'Download {count} approved creative',bundle,'approved-campaign-assets.zip','application/zip')
    except ValueError:st.caption('Download becomes available when an asset is current and content-approved.')
