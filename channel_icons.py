"""Small local vector channel marks for native Markdown labels."""
import base64

SHAPES = {
    'Email': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 6 9 7 9-7"/>',
    'Instagram': '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r=".8" fill="currentColor"/>',
    'Facebook': '<path d="M14 21v-8h3l.5-4H14V7c0-1 .4-2 2-2h2V2h-3c-3 0-5 2-5 5v2H7v4h3v8" fill="#1877f2" stroke="none"/>',
    'LinkedIn': '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 10v7m4 0v-7m0 3c0-4 6-4 6 0v4"/><circle cx="7" cy="7" r=".6"/>',
    'TikTok': '<path d="M14 3v12a4 4 0 1 1-4-4m4-8c0 4 3 6 6 6"/>',
    'X (Twitter)': '<path d="m4 3 16 18M20 3 4 21"/>',
    'SMS': '<path d="M4 4h16v13H9l-5 4z"/><path d="M7 9h10M7 13h7"/>',
    'Paid social': '<path d="m3 9 15-5v15L3 14zm3 6 2 6h3l-2-7M21 8v6"/>',
    'Paid search': '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6M7 10h6"/>',
    'Display advertising': '<rect x="2" y="4" width="20" height="15" rx="2"/><path d="m4 16 5-5 4 4 3-3 4 4M8 22h8"/>',
}


def channel_symbol(channel):
    name={'Email':'mail','Instagram':'photo_camera','Facebook':'groups','LinkedIn':'work',
          'TikTok':'music_note','X (Twitter)':'alternate_email','SMS':'sms',
          'Paid social':'campaign','Paid search':'ads_click','Display advertising':'ad'}.get(channel,'campaign')
    return ':material/'+name+':'


def channel_svg(channel):
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#315b6c" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+SHAPES.get(channel,SHAPES['Email'])+'</svg>'


def channel_mark(channel):
    return f'![{channel}](data:image/svg+xml;base64,{base64.b64encode(channel_svg(channel).encode()).decode()})'


def channel_heading(channel,title):
    import streamlit as st
    st.subheader(title,anchor=False)
