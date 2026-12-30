import json, os
from datetime import date, timedelta
import pandas as pd
import streamlit as st
from google import genai
from pdf_maker import DEFAULT, make_pdf, validate

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

def ask_ai(key, instruction, current):
    prompt = f"""You adjust a Purchase Order layout. Return only JSON with these keys:
colour: blue, green, maroon, grey or orange
compact, highlight_delivery, large_supplier: true or false
order: list using info, parties, payment, items, totals, terms
font: Helvetica, Times or Courier
text_size: small, normal or large
align: left, center or right (heading and logo)
table_style: grid, striped or minimal
highlight_total: true or false
title: heading text, "" for default
footer: extra note at the bottom, "" for none
hide: list from payment, terms, code, hsn, unit, tax
unsupported: short text naming anything requested that these keys cannot do, else ""
Keep current values unless the request changes them.
Current: {json.dumps(current)}
Request: {instruction}"""
    with genai.Client(api_key=key) as client:
        reply = client.models.generate_content(
            model=MODEL, contents=prompt, config={"response_mime_type": "application/json"})
    raw = json.loads(reply.text)
    return validate(raw), str(raw.get("unsupported", ""))

st.set_page_config(page_title="AI Purchase Order Generator", page_icon="📋")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;800&display=swap');
h1,h2,h3,p,label,input,textarea,button {font-family:'Nunito',sans-serif !important}
.hero {background:radial-gradient(ellipse at -10% 70%,#70351c 0 18%,#e8500a 19% 30%,transparent 31%),
 radial-gradient(ellipse at 112% 10%,#c94f16 0 28%,#ff5a00 29% 40%,transparent 41%),
 linear-gradient(160deg,#ff9416,#ff5a00); border-radius:24px; padding:3rem 1.5rem; text-align:center}
.hero h1,.hero p {color:#fff !important}
.hero h1 {font-weight:800; font-size:2.1rem}
.hero a {display:inline-block; background:#fff; color:#ff5a00 !important; padding:.7rem 1.8rem;
 border-radius:40px; font-weight:800; text-decoration:none; box-shadow:0 10px 24px rgba(120,40,0,.35)}
.grid {display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:14px; margin:1.2rem 0}
.tile {background:linear-gradient(135deg,#ff7a0a,#ff5a00); border-radius:14px; padding:1.1rem;
 text-align:center; box-shadow:0 12px 24px rgba(255,90,0,.25)}
.tile b,.tile span {color:#fff; display:block}
[class*="st-key-card"] {background:#fff; border:0; border-radius:16px; padding:1.3rem;
 box-shadow:0 10px 30px rgba(0,0,0,.08)}
.stButton button,.stDownloadButton button {width:100%; min-height:3rem; border-radius:40px; font-weight:800}
.foot {background:#5f4f47; border-radius:16px; padding:2rem; text-align:center; margin-top:2rem}
.foot p {color:#eee !important; margin:0}
</style>
<div class="hero"><h1>Create and share smart<br>purchase orders.</h1>
<p>Fill in the details, let AI style them, download the PDF.</p><a href="#start">START NOW &rarr;</a></div>
<div class="grid">
<div class="tile"><b>1. Details</b><span>Company and supplier</span></div>
<div class="tile"><b>2. Items</b><span>Quantities and tax</span></div>
<div class="tile"><b>3. AI design</b><span>Describe your style</span></div>
<div class="tile"><b>4. Preview</b><span>Download the PDF</span></div>
</div><div id="start"></div>""", unsafe_allow_html=True)
st.session_state.setdefault("spec", dict(DEFAULT))
key = st.sidebar.text_input("Gemini API key", os.environ.get("GEMINI_API_KEY", ""), type="password")

details, lines, design, preview = st.tabs(["1. Details", "2. Items", "3. AI design", "4. Preview"])
po = {}
with details:
    with st.container(border=True, key="card_company"):
        st.subheader("Your company")
        po["company"] = st.text_input("Company name", "Demo Supermarket")
        po["company_address"] = st.text_input("Company address", "Ameerpet, Hyderabad")
        po["company_email"] = st.text_input("Company email", "purchase@example.com")
        buyer = f'{po["company"]}\n{po["company_address"]}'
        po["bill"] = st.text_area("Bill to", buyer)
        po["ship"] = st.text_area("Ship to", buyer)
        logo = st.file_uploader("Company logo", type=["png", "jpg", "jpeg"])
    with st.container(border=True, key="card_supplier"):
        st.subheader("Supplier")
        a, b = st.columns(2)
        po["supplier"] = a.text_input("Supplier name", "Sample Traders")
        po["code"] = b.text_input("Supplier code", "VNDR-104")
        po["address"] = st.text_input("Supplier address", "Sample Street, Pune")
        po["gstin"] = a.text_input("GSTIN", "SAMPLE-GSTIN")
        po["contact"] = b.text_input("Contact", "+91-0000000000")
        po["email"] = st.text_input("Supplier email", "sales@example.com")
    with st.container(border=True, key="card_order"):
        st.subheader("Order")
        a, b = st.columns(2)
        po["number"] = a.text_input("PO number", "2026/PO-12")
        po["date"] = b.date_input("PO date", date.today()).strftime("%d-%m-%Y")
        po["delivery"] = a.date_input("Delivery date", date.today() + timedelta(days=5)).strftime("%d-%m-%Y")
        po["expiry"] = b.number_input("PO expiry (days)", 1, 365, 7)
        po["terms"] = st.text_input("Payment terms", "100% against invoice")
        po["conditions"] = st.text_area("Terms and conditions",
            "1. The order may be cancelled before shipment.\n2. Invoices must quote the PO number and date.")

with lines, st.container(border=True, key="card_items"):
    sample = [["105", "Detergent 5 kg", "3401", 20.0, "nos", 600.0, 5.0],
              ["109", "Soap 150 g", "3401", 25.0, "nos", 60.0, 5.0]]
    cols = ["Code", "Product", "HSN", "Qty", "Unit", "Rate", "Tax %"]
    table = st.data_editor(pd.DataFrame(sample, columns=cols), num_rows="dynamic", hide_index=True)
    po["discount"] = st.number_input("Discount (INR)", 0.0, value=0.0)

with design, st.container(border=True, key="card_ai"):
    instruction = st.text_area("Describe the design or a change", "Highlight the delivery date.")
    if st.button("✨ Apply with AI", type="primary"):
        if not key:
            st.error("Enter your Gemini API key in the sidebar (arrow at the top left).")
        else:
            try:
                with st.spinner("Designing..."):
                    old = st.session_state.spec
                st.session_state.spec, missing = ask_ai(key, instruction, old)
                changed = [k for k, v in st.session_state.spec.items() if old.get(k) != v]
                st.success("Changed: " + (", ".join(changed) or "nothing"))
                if missing:
                    st.warning(f"Not supported yet: {missing}")
            except Exception as e:
                st.error(f"AI request failed: {e}")
    with st.expander("Current layout (JSON)"):
        st.json(st.session_state.spec)

with preview, st.container(border=True, key="card_preview"):
    items = table.dropna(subset=["Product", "Qty", "Rate"]).fillna(
        {"Code": "", "HSN": "", "Unit": "nos", "Tax %": 0}).to_dict("records")
    if not items or any(i["Qty"] <= 0 or i["Rate"] < 0 or i["Tax %"] < 0 for i in items):
        st.warning("Add at least one item with a positive quantity and valid rate and tax.")
    else:
        pdf = make_pdf(po, items, st.session_state.spec, logo.getvalue() if logo else None)
        st.download_button("⬇️ Download PDF", pdf, "purchase_order.pdf", "application/pdf", type="primary")
        st.pdf(pdf)

st.markdown('<div class="foot"><p>AI Purchase Order Generator</p><p>Prototype inspired by SAP Smart Forms</p></div>',
            unsafe_allow_html=True)
