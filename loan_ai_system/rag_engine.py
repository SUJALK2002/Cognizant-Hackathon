import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

# Simple Bank Policy Rules Knowledge Base
BANK_POLICIES = [
    "Green EV Auto Loan requires minimum salary of 30,000 per month. Interest rate is 7.5% per annum. No foreclosure charges after 12 months.",
    "Flexible Home Loan requires minimum salary of 50,000 per month. Interest rate is 8.4% per annum. Maximum tenure is 30 years. Documents required: 6 months bank statement, 3 months salary slip, PAN card, and Aadhaar card.",
    "Personal Flexi Credit requires minimum salary of 25,000 per month. Interest rate is 11.5% per annum. Prepayment penalty is 2% of outstanding principal.",
    "Business Express Line requires minimum 80,000 per month income and 2 years of business continuity. Interest rate is 10.0% per annum. Documents required: GST returns, 2 years ITR, and Business Registration Certificate.",
    "General Eligibility: Debt-to-Income (DTI) ratio must not exceed 50%. Existing EMIs plus new EMI should be less than 50% of monthly income."
]

class PolicyRAG:
    def __init__(self):
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        self.embeddings = self.model.encode(BANK_POLICIES)
        
        # Initialize FAISS Index
        dimension = self.embeddings.shape[1]
        self.index = faiss.IndexFlatL2(dimension)
        self.index.add(np.array(self.embeddings).astype('float32'))

    def retrieve_context(self, query: str, top_k: int = 2) -> str:
        query_vector = self.model.encode([query])
        _, indices = self.index.search(np.array(query_vector).astype('float32'), top_k)
        
        retrieved = [BANK_POLICIES[idx] for idx in indices[0] if idx < len(BANK_POLICIES)]
        return "\n".join(retrieved)

policy_rag_engine = PolicyRAG()