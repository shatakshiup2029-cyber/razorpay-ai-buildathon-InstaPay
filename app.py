import os
import csv
import razorpay
import streamlit as st
import google.generativeai as genai
from dotenv import load_dotenv

# ==========================================
# 1. INITIALIZATION
# ==========================================
load_dotenv()

if "messages" not in st.session_state:
    st.session_state.messages = []

# ==========================================
# 2. API SETUP
# ==========================================
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
razorpay_client = razorpay.Client(
    auth=(os.getenv("RAZORPAY_KEY_ID"), os.getenv("RAZORPAY_KEY_SECRET"))
)

# ==========================================
# 3. AGENT TOOLS (Functions)
# ==========================================
def get_product_info(product_name: str):
    """Searches the inventory for price and stock availability."""
    try:
        with open('products.csv', mode='r') as file:
            reader = csv.DictReader(file)
            for row in reader:
                # Search in both Name and Description
                if product_name.lower() in row['name'].lower() or product_name.lower() in row['description'].lower():
                    stock = int(row['stock'])
                    if stock <= 0:
                        return f"Product Found: {row['name']} but it is currently OUT OF STOCK."
                    
                    return {
                        "name": row['name'],
                        "price": row['price'],
                        "stock": row['stock'],
                        "description": row['description']
                    }
        return "Sorry, we don't have that product in our inventory."
    except Exception as e:
        return f"Inventory Error: {e}"

def create_payment_link(product_name: str, amount: int):
    """Generates a live Razorpay Payment Link for the customer."""
    try:
        data = {
            "amount": int(amount) * 100, # convert to paise
            "currency": "INR",
            "description": f"Payment for {product_name}",
            # FIX: Changed '9999999999' to a valid dummy number to pass Razorpay validation
            "customer": {
                "name": "Buildathon Customer", 
                "email": "customer@example.com", 
                "contact": "9123456780" 
            },
            "notify": {"sms": False, "email": False},
            "reminder_enable": True
        }
        link = razorpay_client.payment_link.create(data)
        return f"SUCCESS: Please share this secure payment link with the user: {link['short_url']}"
    except Exception as e:
        return f"Razorpay API Error: {str(e)}"

# ==========================================
# 4. AI AGENT CONFIG
# ==========================================
SYSTEM_PROMPT = """
You are 'Agentic Commerce Bot', an expert AI sales assistant for an electronics store.
Your goals:
1. Always check product info using 'get_product_info' before discussing price or stock.
2. If a product is out of stock, apologize and suggest something else.
3. Only generate a payment link using 'create_payment_link' when the user confirms they want to buy.
4. Be professional, concise, and helpful.
"""

if "chat" not in st.session_state:
    try:
        model = genai.GenerativeModel(
            model_name='gemini-3.6-flash',
            tools=[get_product_info, create_payment_link],
            system_instruction=SYSTEM_PROMPT # This makes the AI much smarter
        )
        st.session_state.chat = model.start_chat(enable_automatic_function_calling=True)
    except Exception as e:
        st.error(f"Failed to start AI: {e}")

# ==========================================
# 5. STREAMLIT UI
# ==========================================
st.set_page_config(page_title="Razorpay AI Builder", page_icon="💳", layout="centered")
st.title("🛒 Agentic Commerce")
st.caption("Empowering businesses with AI Agents | Razorpay Buildathon 2026")

# Sidebar for Reset
with st.sidebar:
    st.header("Admin Panel")
    if st.button("🔄 Clear Chat History"):
        st.session_state.messages = []
        st.rerun()
    st.info("This agent uses Tool Use (Function Calling) to interact with Razorpay and local CSV inventory.")

# Display Chat History
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ==========================================
# 6. CHAT LOGIC
# ==========================================
if prompt := st.chat_input("I'm looking for a USB hub..."):
    # Save User Message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Generate AI Response
    with st.chat_message("assistant"):
        if "chat" in st.session_state:
            with st.status("Agent searching inventory & preparing order...", expanded=False) as status:
                try:
                    response = st.session_state.chat.send_message(prompt)
                    full_text = response.text
                    status.update(label="Process Complete", state="complete")
                except Exception as e:
                    if "429" in str(e):
                        full_text = "⚠️ Daily Quota Reached. Please check back later or update your API Key."
                        status.update(label="Quota Error", state="error")
                    else:
                        full_text = f"An unexpected error occurred: {e}"
                        status.update(label="Error", state="error")
            
            st.markdown(full_text)
            st.session_state.messages.append({"role": "assistant", "content": full_text})
        else:
            st.error("AI not initialized. Please check your API Key.")