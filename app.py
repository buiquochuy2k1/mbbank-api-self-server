from fastapi.responses import JSONResponse
from fastapi import FastAPI, HTTPException, Depends, Query
from typing import Optional, List
from datetime import datetime, timedelta
import json
import threading
from mbbank import MBBank, MBBankError
from dotenv import load_dotenv
import os
import logging


# ===== Cấu hình tài khoản =====
load_dotenv()
USERNAME = os.getenv("MB_USERNAME")
PASSWORD = os.getenv("MB_PASSWORD")
PROXY = os.getenv("MB_PROXY", None) or None
OCR_CLASS = os.getenv("MB_OCR_CLASS", None) or None

# ===== Cấu hình API KEY =====
API_KEY = os.getenv("API_KEY")


# ===== Biến global giữ session =====
mb_client = None
lock = threading.Lock()

# ===== FastAPI app =====
app = FastAPI(
    title="MBBank API",
    version="1.0.0",
    description="API lấy lịch sử giao dịch MBBank"
)

def verify_api_key(apikey: str = Query(...)):
    if apikey != API_KEY:
        raise HTTPException(status_code=403, detail="Forbidden: Invalid API Key")
        
        
def get_client():
    """Tạo client MBBank nếu chưa có"""
    global mb_client
    with lock:
        if mb_client is None:
            print("[MBBank] Đang đăng nhập...")
            mb_client = MBBank(
                username=USERNAME,
                password=PASSWORD,
                proxy=PROXY,
                ocr_class=OCR_CLASS
            )
            print("[MBBank] Đăng nhập thành công.")
        return mb_client

def reset_client():
    """Reset client khi lỗi session"""
    global mb_client
    with lock:
        mb_client = None

def get_mb_data(days: int = 5):
    """Lấy lịch sử giao dịch N ngày gần nhất"""
    mb = get_client()
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    formatted_transactions = []

    try:
        balance_info = mb.getBalance()
    except MBBankError as e:
        print(f"[MBBank] Lỗi getBalance: {e} → reset session.")
        reset_client()
        mb = get_client()
        balance_info = mb.getBalance()

    for acc in balance_info.get("acct_list", []):
        try:
            tx_history = mb.getTransactionAccountHistory(
                accountNo=acc["acctNo"],
                from_date=start_date,
                to_date=end_date
            )
            for tx in tx_history.get("transactionHistoryList", []):
                formatted_transactions.append({
                    "postDate": tx.get("postingDate", ""),
                    "transactionDate": tx.get("transactionDate", ""),
                    "accountNumber": tx.get("accountNo", ""),
                    "creditAmount": tx.get("creditAmount", ""),
                    "debitAmount": tx.get("debitAmount", ""),
                    "transactionCurrency": tx.get("currency", ""),
                    "transactionDesc": tx.get("description", ""),
                    "balanceAvailable": tx.get("availableBalance", ""),
                    "refNo": tx.get("refNo", ""),
                    "toAccountName": tx.get("benAccountName", ""),
                    "toBank": tx.get("bankName", ""),
                    "toAccountNumber": tx.get("benAccountNo", ""),
                    "type": tx.get("transactionType", "")
                })
        except Exception as e:
            print(f"[MBBank] Lỗi lấy giao dịch cho {acc['acctNo']}: {e}")

    # Lưu log ra file
    with open("mbbank_log.json", "w", encoding="utf-8") as f:
        json.dump(formatted_transactions, f, ensure_ascii=False, indent=2)

    return formatted_transactions

@app.get("/mbbank")
def mbbank_api(days: Optional[int] = 10, _: None = Depends(verify_api_key)):
    try:
        data = get_mb_data(days=days)
        return JSONResponse(content=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
        
        
@app.get("/health")
def health_check():
    try:
        client = get_client()
        return {"status": "ok", "sessionId": getattr(client, "sessionId", None)}
    except Exception as e:
        return {"status": "error", "error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=2001, reload=False, workers=1)
