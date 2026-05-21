from app.schemas.extraction.bank_statement import BankStatementSchema
from app.schemas.extraction.claim_form import InsuranceClaimSchema
from app.schemas.extraction.contract import ContractSchema
from app.schemas.extraction.invoice import InvoiceSchema
from app.schemas.extraction.kyc import KYCDocumentSchema
from app.schemas.extraction.medical import MedicalNoteSchema

SCHEMA_MAP = {
    "invoice": InvoiceSchema,
    "contract": ContractSchema,
    "medical_note": MedicalNoteSchema,
    "claim_form": InsuranceClaimSchema,
    "kyc": KYCDocumentSchema,
    "bank_statement": BankStatementSchema,
}

__all__ = [
    "InvoiceSchema",
    "ContractSchema",
    "MedicalNoteSchema",
    "InsuranceClaimSchema",
    "KYCDocumentSchema",
    "BankStatementSchema",
    "SCHEMA_MAP",
]
