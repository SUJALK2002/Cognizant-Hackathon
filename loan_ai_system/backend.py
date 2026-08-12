import os
import re
import json
import sqlite3
from typing import Optional
from pydantic import BaseModel, Field
from groq import Groq
from dotenv import load_dotenv
from rag_engine import policy_rag_engine

load_dotenv()

# 1. Pydantic Schema with Robust Default Fallbacks
class UserProfile(BaseModel):
    name: Optional[str] = Field(default="Applicant", description="User's name")
    employment_type: Optional[str] = Field(default="Salaried", description="Salaried or Self-Employed")
    monthly_income: Optional[float] = Field(default=0.0, description="Monthly income in numbers")
    existing_emi: Optional[float] = Field(default=0.0, description="Current existing monthly obligations")
    loan_purpose: Optional[str] = Field(default="Personal", description="EV Auto, Home, Business, or Personal")
    requested_amount: Optional[float] = Field(default=0.0, description="Requested loan amount")
    tenure_years: Optional[int] = Field(default=5, description="Desired tenure in years")

# 2. AI Security & Guardrails (PII Masking)
def mask_pii(text: str) -> str:
    """Masks Sensitive Data (10-digit Phone numbers, PAN Cards, Aadhaar)"""
    text = re.sub(r'\b\d{10}\b', '[PHONE_REDACTED]', text)
    text = re.sub(r'\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b', '[PAN_REDACTED]', text, flags=re.IGNORECASE)
    text = re.sub(r'\b\d{4}\s?\d{4}\s?\d{4}\b', '[AADHAAR_REDACTED]', text)
    return text

# 3. RAG-Augmented Groq Chat Generation
def get_chat_response(messages_history: list, user_message: str) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return "System Configuration Error: Missing GROQ_API_KEY in environment variables."

    client = Groq(api_key=api_key)
    
    # Retrieve Relevant Bank Policies via RAG
    relevant_policies = policy_rag_engine.retrieve_context(user_message, top_k=2)
    
    system_prompt = f"""
    You are an expert AI Senior Loan Officer.
    Answer the user's questions clearly, empathetically, and accurately.
    
    CRITICAL INSTRUCTIONS:
    1. Use the official bank policies below to answer policy/document/interest rate queries:
    ---
    {relevant_policies}
    ---
    2. Gently guide the user to share their: Name, Employment Type, Monthly Income, Loan Purpose, Requested Amount, and Preferred Tenure.
    3. Keep answers concise (under 3 sentences per response). Never state false policies.
    """
    
    sanitized_user_msg = mask_pii(user_message)
    full_messages = [{"role": "system", "content": system_prompt}] + messages_history + [{"role": "user", "content": sanitized_user_msg}]
    
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=full_messages,
        temperature=0.3
    )
    return response.choices[0].message.content

# 4. Extract Structured Profile with Null-Sanitization
def extract_profile_from_chat(chat_history_text: str) -> UserProfile:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing in environment variables.")

    client = Groq(api_key=api_key)

    prompt = f"""
    Analyze the conversation transcript below and extract structured lead info into a valid JSON object.
    
    CRITICAL INSTRUCTIONS:
    - Never return null or None for any key. 
    - If a field was not mentioned in the transcript, use these exact default values:
      "name": "Applicant",
      "employment_type": "Salaried",
      "monthly_income": 0.0,
      "existing_emi": 0.0,
      "loan_purpose": "Personal",
      "requested_amount": 0.0,
      "tenure_years": 5

    Transcript:
    {chat_history_text}

    Return ONLY valid JSON matching this schema.
    """

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"}
    )

    data = json.loads(response.choices[0].message.content)
    
    # Dynamic sanitization to convert any nulls into explicit type fallbacks
    sanitized_data = {
        "name": str(data.get("name") or "Applicant"),
        "employment_type": str(data.get("employment_type") or "Salaried"),
        "monthly_income": float(data.get("monthly_income") or 0.0),
        "existing_emi": float(data.get("existing_emi") or 0.0),
        "loan_purpose": str(data.get("loan_purpose") or "Personal"),
        "requested_amount": float(data.get("requested_amount") or 0.0),
        "tenure_years": int(data.get("tenure_years") or 5)
    }

    return UserProfile(**sanitized_data)

# 5. Deterministic EMI Math Engine
def calculate_emi(principal: float, annual_rate: float, tenure_years: int) -> tuple[float, float, float]:
    if principal <= 0 or tenure_years <= 0 or annual_rate <= 0:
        return 0.0, 0.0, 0.0
    r = annual_rate / (12 * 100)
    n = tenure_years * 12
    emi = principal * r * ((1 + r)**n) / (((1 + r)**n) - 1)
    
    total_payment = emi * n
    total_interest = total_payment - principal
    return round(emi, 2), round(total_payment, 2), round(total_interest, 2)

# 6. Policy & Income Rule Matching Engine
def evaluate_loan_application(profile: UserProfile):
    purpose = (profile.loan_purpose or "").lower()
    
    if "ev" in purpose or "car" in purpose or "auto" in purpose:
        prod_name, rate, min_inc = "Green EV Auto Loan", 7.5, 30000
    elif "home" in purpose or "house" in purpose:
        prod_name, rate, min_inc = "Flexible Home Loan", 8.4, 50000
    elif "business" in purpose:
        prod_name, rate, min_inc = "Business Express Line", 10.0, 80000
    else:
        prod_name, rate, min_inc = "Personal Flexi Credit", 11.5, 25000

    emi, total_pay, total_int = calculate_emi(profile.requested_amount, rate, profile.tenure_years)
    
    # Calculate Debt-to-Income (DTI) Ratio Risk
    total_monthly_debt = (profile.existing_emi or 0.0) + emi
    income = profile.monthly_income or 0.0
    dti = (total_monthly_debt / income) * 100 if income > 0 else 100.0
    
    eligible = income >= min_inc and dti <= 55.0
    
    return {
        "product_name": prod_name,
        "interest_rate": rate,
        "emi": emi,
        "total_payment": total_pay,
        "total_interest": total_int,
        "dti_ratio": round(dti, 1),
        "eligible": eligible,
        "reason": "Approved based on income & DTI compliance." if eligible else f"Income below ₹{min_inc:,} threshold or DTI ratio excessive (>55%)."
    }

# 7. Save Lead into SQLite Database
def save_lead_record(user_id: int, profile: UserProfile, eval_res: dict):
    conn = sqlite3.connect('leads.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO leads (user_id, name, employment_type, monthly_income, existing_emi, loan_purpose, requested_amount, tenure_years, recommended_product, calculated_emi, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        user_id, profile.name, profile.employment_type, profile.monthly_income, 
        profile.existing_emi, profile.loan_purpose, profile.requested_amount, 
        profile.tenure_years, eval_res["product_name"], eval_res["emi"], 
        "Pre-Approved" if eval_res["eligible"] else "Under Review"
    ))
    conn.commit()
    conn.close()