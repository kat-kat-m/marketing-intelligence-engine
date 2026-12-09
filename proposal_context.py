"""Readable, grounded proposal context and explicit scheduling defaults."""
from datetime import date

EMAIL_OBJECTIVES = ['Reengagement', 'Branding', 'Conversion']
OTHER_OBJECTIVES = ['Acquisition', 'Retention / targeted interest', 'Awareness']
SEND_TIME = '10:00'
SEND_ZONE = 'America/New_York'
INTERESTS = {'Culture seekers':'cultural experiences', 'Food lovers':'food and local cuisine',
             'Active explorers':'walking and active trips', 'Slow travellers':'slow travel',
             'Nature lovers':'nature and wildlife'}


def objective_for_email(value):
    return value if value in EMAIL_OBJECTIVES else {
        'Acquisition': 'Conversion', 'Awareness': 'Branding',
        'Retention / targeted interest': 'Reengagement',
    }.get(value, 'Branding')


def normalize_saved_email(entry,store,data=None):
    """Upgrade an old email objective once, preserving edit and approval history."""
    if entry and entry.get('channel')=='Email' and entry.get('objective') not in EMAIL_OBJECTIVES:
        objective=demo_context(entry,data)['objective'] if data else objective_for_email(entry.get('objective'))
        return store.save(dict(entry,objective=objective))
    return entry


def demo_context(entry, data):
    products = [p for p in data['Products'] if p['product_id'] in entry['product_ids']]
    campaign = next((c for c in data['Campaigns'] if c['campaign_id'] == entry.get('campaign_id')), None)
    selected_sources = set(entry.get('source_ids', []))
    evidence, reasons = [], []
    changes = []
    sources = [p['product_id'] for p in products]
    for p in products:
        name = p['trip_name']
        seats = f"{p['available_seats']:g} seats available for {date.fromisoformat(p['departure_date']).strftime('%d %b %Y')}"
        evidence.append({'Evidence': name, 'Finding': seats + '. ' + p.get('selling_point', ''), 'Source': 'Product workbook · listed departure'})
        reasons.append(f"{name} has {p['available_seats']:g} seats to sell")
        sales = [r for r in data['Sales'] if r['product_id'] == p['product_id']]
        if sales:
            months = sorted({r['booking_month'] for r in data['Sales']})
            first = sum(r['booked_travellers'] for r in sales if r['booking_month'] == months[0])
            last = sum(r['booked_travellers'] for r in sales if r['booking_month'] == months[-1])
            if first:
                change = (last-first)/first*100
                changes.append(change)
                period = date.fromisoformat(months[0]).strftime('%b')+'–'+date.fromisoformat(months[-1]).strftime('%b %Y')
                evidence.append({'Evidence': name+' · bookings', 'Finding': f'{first:g} → {last:g} booked travellers ({change:+.1f}%, {period}), before cancellations; cause unknown.', 'Source': 'Sales workbook · both channels combined'})
                reasons.append(f"booked travellers {'fell' if change<0 else 'grew'} {abs(change):.1f}%" if change else 'booked travellers were unchanged')
            sources += [r['sales_id'] for r in sales]
    signals = [s for s in data['Signals'] if s['signal_id'] in selected_sources and set(s['product_ids'].split(';')) & set(entry['product_ids'])]
    for signal in signals:
        evidence.append({'Evidence': signal['theme'], 'Finding': signal['summary'], 'Source': 'Fictional '+signal['source_type']+' · not a verified trend'})
        sources.append(signal['signal_id'])
    objective = ('Conversion' if campaign and campaign['priority']==1 else 'Branding' if campaign else
                 'Reengagement' if any(c<0 for c in changes) else 'Conversion' if any(c>0 for c in changes) else 'Branding')
    audience = entry['audience']
    if entry['channel']=='Email' and 'opted-in' not in audience.lower():
        audience = 'Opted-in subscribers interested in '+INTERESTS.get(audience,audience.lower())
    features = '; '.join(p.get('selling_point', '') for p in products if p.get('selling_point'))
    if campaign:
        why = f"Scheduled for {campaign['name']} ({date.fromisoformat(campaign['start_date']).strftime('%d %b')}–{date.fromisoformat(campaign['end_date']).strftime('%d %b')}). {campaign['offer']}."
        evidence.insert(0, {'Evidence': campaign['name'], 'Finding': campaign['offer']+'. '+campaign['terms'], 'Source': 'Campaign workbook · current offer and eligibility'})
        sources.append(campaign['campaign_id'])
    else:
        why = '; '.join(reasons)+'.' if reasons else 'Choose products to see the supporting facts.'
    if features:
        supplied_groups=list(dict.fromkeys(p['audience'] for p in products))
        if all(group.lower() in audience.lower() or INTERESTS.get(group,group).lower() in audience.lower() for group in supplied_groups):
            why += f" Lead with {features.lower()}: the product data identifies {', '.join(supplied_groups).lower()} as its audience."
        else:
            why += f" Lead with {features.lower()}. Product audiences are {', '.join(supplied_groups).lower()}; check their fit with this broader segment."
    if signals:
        why += ' A related fictional signal supports the angle; it is not evidence of a real trend.'
    topic = entry['topic']
    if len(products)==1 and topic==products[0]['trip_name'] and features:
        topic += ': '+features[0].lower()+features[1:]
    if campaign:
        card_reason=campaign['name']+' · '+campaign['offer']+'.'
    else:
        inventory=sum(p['available_seats'] for p in products)
        card_reason=f'{inventory:g} seats available on the listed departure'+('s' if len(products)>1 else '')+'.'
        if len(changes)==1:
            card_reason+=f" Bookings {'down' if changes[0]<0 else 'up'} {abs(changes[0]):.1f}% across the supplied period."
        if signals:
            card_reason+=' Related fictional signal supports the angle.'
    return dict(topic=topic, audience=audience, objective=objective, why=why, card_reason=card_reason,
                evidence=evidence, source_ids=list(dict.fromkeys(sources)))
