"""Evidence selection for a short, editable English-language brand brief."""
import re

PROMOTION = re.compile(r"\b(book now|book .{0,55}today|buy now|shop now|sign up|subscribe|cookies?|privacy policy|best|remarkable|unforgettable|experience of a lifetime|world.class|leading|award.winning|industry.leader|limited.time)\b", re.I)
ACTIONS = {'offer':'offers','provide':'provides','design':'designs','build':'builds','make':'makes','organise':'organises','organize':'organizes','operate':'operates','run':'runs','manufacture':'manufactures','develop':'develops','deliver':'delivers','specialize':'specializes','specialise':'specialises','help':'helps','teach':'teaches','sell':'sells','create':'creates','connect':'connects','work':'works','are':'is'}
VERBS = '|'.join(ACTIONS)
SENTENCES = re.compile(r'(?<=[.!?])\s+')


def editorial_draft(company, pages):
    name = company.strip() or pages[0][1].meta.get('og:site_name','').strip()
    candidates, passages, evidence = [], [], []
    for url,page in pages:
        about = bool(re.search(r'about|who-we-are|our-story',url,re.I))
        sources = [(tag,value) for tag,value in page.blocks if tag in ('p','h1','h2')]
        sources += [('meta',page.meta.get('description','')),('meta',page.meta.get('og:description',''))]
        for tag,text in sources:
            for sentence in SENTENCES.split(text):
                sentence=sentence.strip()
                if not 12<=len(sentence)<=380 or PROMOTION.search(sentence):
                    continue
                if tag=='p' and len(sentence.split())>=7:
                    passages.append((url,sentence))
                intro=''
                if name:
                    m=re.fullmatch(r'We\s+('+VERBS+r')\s+(.+)',sentence,re.I)
                    if m and not re.search(r'\b(we|our|us|you|your|proud|passionate|committed|delighted|excited|here to)\b',m[2],re.I):
                        intro=f'{name} {ACTIONS[m[1].lower()]} {m[2]}'
                    elif re.match(re.escape(name)+r'(?:\s+\([A-Z0-9&.-]{2,12}\))?\s+(is|'+ '|'.join(ACTIONS.values())+r')\s+',sentence,re.I):
                        intro=sentence
                if intro:
                    candidates.append((10*about+5*(tag=='p'),intro.rstrip('.!?')+'.',url,sentence))
                elif name and tag in ('h1','h2','meta'):
                    match=re.search(r'\bsmall[- ]group (?:adventure )?(?:trips|tours)(?: worldwide)?\b',sentence,re.I)
                    if match:
                        candidates.append((-1,f'{name} offers {match[0].lower()}.',url,sentence))
            # A promotional headline can still explicitly name a product category.
            if name and tag=='h1' and (m:=re.search(r'\bsmall[- ]group (?:adventure )?(?:trips|tours)(?: worldwide)?\b',text,re.I)):
                candidates.append((-2,f'{name} offers {m[0].lower()}.',url,text))
    intro=''
    if candidates:
        _,intro,url,quote=max(candidates,key=lambda x:x[0])
        evidence.append(('Company introduction',url,quote))
    guidance=[]
    patterns=[
        (r'\b(?:you|your)\b','Address the reader directly when describing what they can do or expect.'),
        (r'\b(?:local guides?|local leaders?|local communities|family.run|locally owned)\b','Name the people involved and explain their role in the experience.'),
        (r'\b(?:built from|made from|crafted from|designed with|manufactured using)\b','Describe materials or methods when explaining a product feature.'),
        (r'\b(?:we|our team)\s+(?:'+VERBS+r')\b','Use first person when explaining the work the company does.'),
    ]
    for pattern,rule in patterns:
        hits=[(u,t) for u,t in passages if re.search(pattern,t,re.I)]
        if hits:
            guidance.append(rule)
            evidence.append(('Writing guidance',*hits[0]))
    return dict(description=intro,voice='\n'.join(guidance),editorial_evidence=evidence)
