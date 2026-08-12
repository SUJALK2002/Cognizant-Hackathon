import os
import sqlite3
import pandas as pd
import streamlit as st

from database import init_db, authenticate_user, create_user
from backend import get_chat_response, extract_profile_from_chat, evaluate_loan_application, save_lead_record, calculate_emi

# Page Configuration
st.set_page_config(page_title="FinTech AI Loan Portal", page_icon="🏦", layout="wide")
init_db()

# Custom CSS Styling (Fixed metric text visibility for dark mode/light mode)
st.markdown("""
<style>
    /* Metric Card Container Styling */
    div[data-testid="stMetric"] {
        background-color: #1e293b !important;
        padding: 16px !important;
        border-radius: 12px !important;
        border: 1px solid #334155 !important;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1) !important;
    }
    
    /* Ensure label text inside metrics is clearly visible */
    div[data-testid="stMetricLabel"] {
        color: #94a3b8 !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
    }
    
    /* Ensure value text inside metrics is clearly visible */
    div[data-testid="stMetricValue"] {
        color: #f8fafc !important;
        font-weight: 700 !important;
    }

    .main-card {
        background-color: #0f172a; 
        padding: 20px; 
        border-radius: 12px; 
        border: 1px solid #334155; 
        margin-bottom: 20px;
    }
    .stButton>button {
        width: 100%; 
        border-radius: 8px; 
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

# Session State Auth Initialization
if "user" not in st.session_state:
    st.session_state.user = None

# ==================== AUTHENTICATION SCREEN ====================
if not st.session_state.user:
    st.title("🏦 Enterprise FinTech Loan Portal")
    st.caption("Secure AI-Powered Personal Loan Advisory & Application Platform")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        auth_mode = st.radio("Select Action", ["Login", "Register"], horizontal=True)
        
        with st.form("auth_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            
            if auth_mode == "Register":
                role = st.selectbox("Role", ["customer", "admin"])
                submit = st.form_submit_button("Create Account")
                if submit:
                    if username and password:
                        success, msg = create_user(username, password, role)
                        if success:
                            st.success(msg + " Please switch to Login.")
                        else:
                            st.error(msg)
                    else:
                        st.warning("Please fill in all fields.")
            else:
                submit = st.form_submit_button("Sign In")
                if submit:
                    user_data = authenticate_user(username, password)
                    if user_data:
                        st.session_state.user = user_data
                        st.success(f"Welcome back, {username}!")
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")
        
        st.info("💡 **Demo Credentials:**\n- Customer: `john_doe` / `user123`\n- Admin: `admin` / `admin123`")
    st.stop()

# ==================== MAIN APPLICATION LAYOUT ====================

# Top Header Bar
top_c1, top_c2 = st.columns([4, 1])
with top_c1:
    st.title(f"Welcome, {st.session_state.user['username'].capitalize()} 👋")
    st.caption(f"Role: **{st.session_state.user['role'].upper()}**")
with top_c2:
    if st.button("🚪 Logout"):
        st.session_state.user = None
        st.rerun()

st.markdown("---")

# Role-Based View Switcher
if st.session_state.user["role"] == "admin":
    tabs = st.tabs(["📊 Executive Admin Dashboard", "💬 Loan Officer Chat Assistant"])
else:
    tabs = st.tabs(["💬 AI Loan Advisor", "🧮 Interactive EMI Calculator", "📋 My Saved Offers"])

# ==================== CUSTOMER TAB 1: AI ADVISOR ====================
with tabs[0]:
    if st.session_state.user["role"] != "admin":
        st.subheader("🤖 Consult with your Dedicated AI Advisor")
        st.write("Ask questions about loan policies, required documents, or share your requirements.")

        # Sidebar Progress Tracker
        with st.sidebar:
            st.markdown("### 📋 Application Progress")
            st.progress(35)
            st.caption("Step 1: Consultation & Assessment")

        if "messages" not in st.session_state:
            st.session_state.messages = [
                {"role": "assistant", "content": "Hello! I am your AI Loan Advisor. What loan product are you exploring today (EV Auto, Home, Business, or Personal)?"}
            ]

        # Render Chat History
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])

        # Chat Input Box
        if user_msg := st.chat_input("Type your question or detail..."):
            st.session_state.messages.append({"role": "user", "content": user_msg})
            with st.chat_message("user"):
                st.write(user_msg)

            with st.spinner("AI is thinking..."):
                chat_history_formatted = st.session_state.messages[:-1]
                reply = get_chat_response(chat_history_formatted, user_msg)
                
            st.session_state.messages.append({"role": "assistant", "content": reply})
            with st.chat_message("assistant"):
                st.write(reply)

        st.markdown("---")
        
        # Action Button to Extract Profile & Evaluate
        if st.button("🚀 Evaluate Eligibility & Generate Instant Offer"):
            full_transcript = "\n".join([f"{m['role']}: {m['content']}" for m in st.session_state.messages])
            
            with st.spinner("Analyzing financial profile & evaluating bank rules..."):
                try:
                    profile = extract_profile_from_chat(full_transcript)
                    
                    # Minimum input guardrail check
                    if profile.monthly_income <= 0 or profile.requested_amount <= 0:
                        st.warning("⚠️ Please mention your **monthly income** and **requested loan amount** in the chat before generating your assessment!")
                    else:
                        eval_res = evaluate_loan_application(profile)
                        save_lead_record(st.session_state.user["id"], profile, eval_res)
                        
                        st.markdown("### 🎯 Your Personal Loan Assessment")
                        
                        if eval_res["eligible"]:
                            st.success(f"🎉 **PRE-APPROVED!** {eval_res['reason']}")
                        else:
                            st.warning(f"⚠️ **ATTENTION:** {eval_res['reason']}")

                        col_a, col_b, col_c, col_d = st.columns(4)
                        col_a.metric("Applicant Name", profile.name)
                        col_b.metric("Recommended Loan", eval_res["product_name"])
                        col_c.metric("Interest Rate", f"{eval_res['interest_rate']}% p.a.")
                        col_d.metric("Monthly EMI", f"₹{eval_res['emi']:,.2f}")

                        # Detailed Financial Breakdown
                        st.markdown("#### 📊 Financial Overview")
                        m1, m2, m3 = st.columns(3)
                        m1.metric("Principal Amount", f"₹{profile.requested_amount:,.2f}")
                        m2.metric("Total Interest", f"₹{eval_res['total_interest']:,.2f}")
                        m3.metric("Debt-to-Income (DTI)", f"{eval_res['dti_ratio']}%")

                except Exception as e:
                    st.error(f"Error evaluating offer: {e}")

# ==================== CUSTOMER TAB 2: INTERACTIVE EMI CALCULATOR ====================
if st.session_state.user["role"] == "customer":
    with tabs[1]:
        st.subheader("🧮 Interactive Loan & EMI Simulator")
        st.caption("Adjust sliders below to customize your loan amount, interest, and tenure.")

        c1, c2 = st.columns([1, 1])
        with c1:
            amount = st.slider("Loan Amount (₹)", min_value=50000, max_value=10000000, value=500000, step=25000)
            rate = st.slider("Annual Interest Rate (%)", min_value=5.0, max_value=20.0, value=8.5, step=0.1)
            tenure = st.slider("Tenure (Years)", min_value=1, max_value=30, value=5, step=1)

            emi, total_pay, total_int = calculate_emi(amount, rate, tenure)

        with c2:
            st.markdown("#### Repayment Breakdown")
            st.metric("Estimated Monthly EMI", f"₹{emi:,.2f}")
            st.metric("Total Payable Amount", f"₹{total_pay:,.2f}")
            st.metric("Total Interest Payable", f"₹{total_int:,.2f}")

            # Visual Chart Breakdown
            chart_df = pd.DataFrame({
                "Category": ["Principal Amount", "Total Interest"],
                "Amount (₹)": [amount, total_int]
            })
            st.bar_chart(chart_df, x="Category", y="Amount (₹)")

    # ==================== CUSTOMER TAB 3: SAVED OFFERS ====================
    with tabs[2]:
        st.subheader("📋 My Saved Loan Applications")
        conn = sqlite3.connect('leads.db')
        user_leads = pd.read_sql_query("SELECT * FROM leads WHERE user_id = ? ORDER BY id DESC", conn, params=(st.session_state.user["id"],))
        conn.close()

        if user_leads.empty:
            st.info("You have no saved applications yet. Chat with the AI Advisor to create one!")
        else:
            st.dataframe(user_leads, use_container_width=True)

# ==================== ADMIN DASHBOARD ====================
if st.session_state.user["role"] == "admin":
    with tabs[0]:
        st.subheader("📊 Executive Lead Pipeline & Analytics Dashboard")
        
        conn = sqlite3.connect('leads.db')
        all_leads = pd.read_sql_query("SELECT * FROM leads ORDER BY id DESC", conn)
        conn.close()

        if all_leads.empty:
            st.info("No customer applications submitted yet.")
        else:
            kpi1, kpi2, kpi3, kpi4 = st.columns(4)
            kpi1.metric("Total Leads Captured", len(all_leads))
            kpi2.metric("Total Loan Volume", f"₹{all_leads['requested_amount'].sum():,.0f}")
            kpi3.metric("Avg Requested Loan", f"₹{all_leads['requested_amount'].mean():,.0f}")
            kpi4.metric("Pre-Approved Leads", len(all_leads[all_leads['status'] == 'Pre-Approved']))

            st.markdown("---")
            st.markdown("### 📑 Full Lead Pipeline")
            st.dataframe(all_leads, use_container_width=True)

            st.markdown("### 📈 Lead Demand Distribution by Category")
            st.bar_chart(all_leads, x="loan_purpose", y="requested_amount")