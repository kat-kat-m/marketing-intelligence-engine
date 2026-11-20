"""A source-to-campaign illustration for the planning workspace."""
import streamlit as st
import base64


def render_hero():
    markup='''<style>
.hero{grid-template-columns:1fr 1.15fr;gap:30px;padding:36px}
.hero h1{font-size:clamp(32px,3.7vw,50px)}
.gtm-diagram{min-width:0}.gtm-diagram img{width:100%;height:auto;display:block}
@media(max-width:760px){.hero{grid-template-columns:1fr;padding:24px}.gtm-diagram{max-width:560px}}
</style>
<section class="hero"><div><div class="eyebrow">Business-led marketing</div>
<h1>Turn business intelligence<br><span>into marketing action.</span></h1>
<p>Bring sales, customer insights, available capacity and market signals together to build an evidence-led marketing calendar—then create email, social media and advertising from the agreed plan.</p></div>
<div class="gtm-diagram"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 590 320" role="img" aria-label="Business performance, customer insights, competitor activity and market signals feed GTM intelligence, leading to a marketing calendar, email, social media and advertising.">
<defs><pattern id="gtm-dots" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".8" fill="#96b8d3" opacity=".45"/></pattern><linearGradient id="gtm-core" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#315b6c"/><stop offset="1" stop-color="#173b47"/></linearGradient></defs>
<rect x="1" y="1" width="588" height="318" rx="20" fill="#193a45" stroke="#547b7e"/><rect x="1" y="1" width="588" height="318" rx="20" fill="url(#gtm-dots)"/>
<text x="24" y="30" fill="#e4b48d" font-family="sans-serif" font-size="10" font-weight="700" letter-spacing="2">BUSINESS EVIDENCE → MARKETING ACTION</text>
<g fill="none" stroke="#89aaa5" stroke-width="2"><path d="M207 77C240 77 237 155 268 155"/><path d="M207 129C237 129 241 155 268 155"/><path d="M207 181C237 181 241 155 268 155"/><path d="M207 233C240 233 237 155 268 155"/><path d="M393 155C410 155 408 77 425 77"/><path d="M393 155C410 155 408 129 425 129"/><path d="M393 155C410 155 408 181 425 181"/><path d="M393 155C410 155 408 233 425 233"/></g>
<g fill="#edf3f1" stroke="#739d9b"><rect x="23" y="55" width="184" height="44" rx="10"/><rect x="23" y="107" width="184" height="44" rx="10"/><rect x="23" y="159" width="184" height="44" rx="10"/><rect x="23" y="211" width="184" height="44" rx="10"/></g>
<g fill="none" stroke="#527f7d" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M36 84V72m6 12V67m6 17V76"/><circle cx="42" cy="121" r="4"/><path d="M35 137v-4c0-6 14-6 14 0v4"/><circle cx="38" cy="179" r="3"/><circle cx="48" cy="179" r="3"/><path d="M33 189c0-6 10-6 10 0m0 0c0-6 10-6 10 0"/><path d="m34 235 5-7 5 5 7-10"/></g>
<g fill="#344d60" font-family="sans-serif" font-size="12" font-weight="600"><text x="62" y="82">Business performance</text><text x="62" y="134">Customer insights</text><text x="62" y="186">Competitor activity</text><text x="62" y="238">Market signals</text></g>
<circle cx="330" cy="155" r="76" fill="#315b6c" opacity=".06"/><rect x="268" y="93" width="125" height="125" rx="24" fill="url(#gtm-core)"/>
<g fill="none" stroke="#e4b48d" stroke-width="1.7"><circle cx="330" cy="126" r="8"/><path d="m314 138 7-5m18 0 7 5m-16-4v10"/><circle cx="311" cy="140" r="3"/><circle cx="349" cy="140" r="3"/><circle cx="330" cy="148" r="3"/></g>
<text x="330" y="175" text-anchor="middle" fill="white" font-family="sans-serif" font-size="13" font-weight="700">GTM intelligence</text>
<g fill="#edf3f1" stroke="#739d9b"><rect x="425" y="55" width="140" height="44" rx="10"/><rect x="425" y="107" width="140" height="44" rx="10"/><rect x="425" y="159" width="140" height="44" rx="10"/><rect x="425" y="211" width="140" height="44" rx="10"/></g>
<g fill="none" stroke="#527f7d" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="436" y="70" width="14" height="13" rx="2"/><path d="M436 74h14m-10-6v4m6-4v4"/><rect x="436" y="123" width="14" height="11" rx="2"/><path d="m436 124 7 5 7-5"/><circle cx="440" cy="177" r="3"/><circle cx="447" cy="183" r="3"/><path d="M434 188c0-6 9-6 9 0m0 4c0-6 9-6 9 0"/><path d="m436 231 13-5v13l-13-5zm2 4 2 7"/></g>
<g fill="#132b3a" font-family="sans-serif" font-size="10.5" font-weight="700"><text x="457" y="81">Marketing calendar</text><text x="457" y="134">Email</text><text x="457" y="186">Social media</text><text x="457" y="238">Advertising</text></g>
<text x="24" y="291" fill="#c6dcda" font-family="sans-serif" font-size="10" letter-spacing=".6">WHAT TO MARKET. WHO TO REACH. WHEN TO ACT. WHY IT MATTERS.</text>
</svg></div></section>'''
    start=markup.index('<svg ');end=markup.index('</svg>',start)+len('</svg>')
    graphic=base64.b64encode(markup[start:end].encode()).decode()
    markup=markup[:start]+'<img src="data:image/svg+xml;base64,'+graphic+'" alt="Business performance, customer insights, competitor activity and market signals feed GTM intelligence, leading to a marketing calendar, email, social media and advertising.">'+markup[end:]
    st.html(markup)
