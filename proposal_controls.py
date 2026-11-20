"""Clear proposal controls for products, geography and campaign membership."""
import streamlit as st
from planner import constraints
from proposal_context import demo_context
from campaign_layer import alignment_issues
from audience_regions import REGION_LABELS, region_name, normalize_region


def region_input(store,entry):
    options=list(dict.fromkeys(list(REGION_LABELS)+store.get('audience_regions',[])+[entry.get('market','US')]))
    return st.selectbox('Audience region',options,index=options.index(entry.get('market','US')),format_func=region_name,accept_new_options=True,
                        help='Where the audience lives, not the product destination. Select a country or region, or type a new one to add it.')


def save_region(store,region):
    region=normalize_region(region)
    if not region:raise ValueError('Choose an audience region.')
    regions=store.get('audience_regions',[])
    if region not in regions:store.put('audience_regions',regions+[region])
    return region


def product_input(entry,products):
    catalog={p['product_id']:p for p in products}
    selected=[pid for pid in entry['product_ids'] if pid in catalog]
    label=lambda pid:catalog[pid].get('trip_name',catalog[pid].get('name',pid))
    st.markdown('**Products in this proposal**')
    st.write(', '.join(label(pid) for pid in selected) if selected else 'No products selected')
    with st.popover('Change products',icon=':material/edit:'):
        changed=st.multiselect('Choose products',list(catalog),default=selected,format_func=label)
        checked=st.checkbox('I have checked that the topic and audience match these products')
    return changed,checked


def assign_campaigns(store,entry,selected,data=None):
    allowed={'brief:'+b['id'] for b in store.get('campaign_briefs',[])}|{'offer:'+c['campaign_id'] for c in (data or {}).get('Campaigns',[])}
    if set(selected)-allowed:raise ValueError('Choose an existing campaign.')
    offers=[key[6:] for key in selected if key.startswith('offer:')]
    links=[key[6:] for key in selected if key.startswith('brief:')]
    if len(offers)>1:raise ValueError('Choose one promotion or launch offer per proposal. You can also link multiple wider campaigns.')
    candidate=dict(entry,alignment_ids=links)
    if data is not None:
        offer=next((c for c in data['Campaigns'] if c['campaign_id'] in offers),{})
        candidate.update(campaign_id=offer.get('campaign_id',''),offer=offer.get('offer',''),terms=offer.get('terms',''))
        context=demo_context(candidate,data)
        candidate.update(rationale=context['why'],source_ids=context['source_ids'])
    problems=(constraints(candidate,data) if data else [])+alignment_issues(candidate,store.get('campaign_briefs',[]))
    if problems:raise ValueError('\n\n'.join(problems))
    return store.save(candidate)


def campaign_response(store,entry,data=None):
    names=[]
    missing=False
    if entry.get('campaign_id'):
        campaign=next((c for c in (data or {}).get('Campaigns',[]) if c['campaign_id']==entry['campaign_id']),None)
        if campaign:names.append(campaign['name'])
        else:missing=True
    briefs={b['id']:b for b in store.get('campaign_briefs',[])}
    for bid in entry.get('alignment_ids',[]):
        if bid in briefs:names.append(briefs[bid]['name'])
        else:missing=True
    if missing:return 'Campaign details need review.'
    return 'Part of '+', '.join(dict.fromkeys(names))+'.' if names else 'Standalone activity.'


def campaign_assignment(store,entry,data=None):
    st.write('**Bigger campaign:** '+campaign_response(store,entry,data))
