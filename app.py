import json, os
from datetime import date, timedelta
import pandas as pd
import streamlit as st
from google import genai
from pdf_maker import DEFAULT, make_pdf, validate

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

def ask_ai(key, instruction, current):
    prompt = f"""You adjust a Purchase Order layout. Return only JSON with these keys:
colour: blue, green, maroon or grey
compact, highlight_delivery, large_supplier: true or false
order: list using info, supplier, items, delivery, totals, signature
Keep current values unless the request changes them.
Current: {json.dumps(current)}
Request: {instruction}"""
    reply = genai.Client(api_key=key).models.generate_content(
        model=MODEL, contents=prompt, config={"response_mime_type": "application/json"})
    return validate(json.loads(reply.text))

st.set_page_config(page_title="AI Purchase Order Generator")
st.title("AI Purchase Order Generator")
st.session_state.setdefault("spec", dict(DEFAULT))
key = st.sidebar.text_input("Gemini API key", os.environ.get("GEMINI_API_KEY", ""), type="password")

po = {"number": st.text_input("PO number", "4500000001"),
      "date": st.date_input("PO date", date.today()),
      "plant": st.text_input("Plant", "1000 - Hyderabad"),
      "company": st.text_area("Company", "Demo Industries Ltd\nHyderabad"),
      "supplier": st.text_area("Supplier", "Sample Suppliers Pvt Ltd\nPune"),
      "delivery": st.date_input("Delivery date", date.today() + timedelta(days=14)),
      "terms": st.text_input("Payment terms", "Net 30 days"),
      "tax_rate": st.number_input("Tax %", 0.0, 100.0, 18.0)}

st.subheader("Items")
table = st.data_editor(pd.DataFrame([{"Code": "MAT-001", "Description": "Steel bolts",
                                      "Quantity": 100.0, "Unit price": 5.5}]),
                       num_rows="dynamic", hide_index=True)
logo = st.file_uploader("Company logo (optional)", type=["png", "jpg", "jpeg"])

st.subheader("AI document instructions")
instruction = st.text_area("Describe the design or a change",
                           "Use a green corporate design and highlight the delivery date.")
if st.button("Apply with AI"):
    if not key:
        st.error("Enter your Gemini API key in the sidebar.")
    else:
        try:
            st.session_state.spec = ask_ai(key, instruction, st.session_state.spec)
            st.success("Layout updated.")
        except Exception as e:
            st.error(f"AI request failed: {e}")
with st.expander("Current layout (JSON)"):
    st.json(st.session_state.spec)

items = table.dropna(subset=["Description", "Quantity", "Unit price"]).fillna("").to_dict("records")
if not items or any(i["Quantity"] <= 0 or i["Unit price"] < 0 for i in items):
    st.warning("Add at least one item with a positive quantity and a valid price.")
else:
    pdf = make_pdf(po, items, st.session_state.spec, logo.getvalue() if logo else None)
    st.download_button("Download PDF", pdf, f'PO_{po["number"]}.pdf', "application/pdf")
    st.pdf(pdf)
