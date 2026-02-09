"""
航空客服工具 MCP Server
16 个工具函数封装为 MCP Server，部署到 ECS 通过 HTTP 提供服务
"""

import os
import json
import random
from datetime import datetime
from pathlib import Path
from mcp.server.fastmcp import FastMCP

# 创建 MCP Server
mcp = FastMCP(
    "airline-tools-server",
    host="0.0.0.0",
    port=int(os.getenv("MCP_PORT", "8080"))
)

# ============================================================
# 数据加载
# ============================================================

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))


def load_json_data(filename: str) -> dict:
    """从 JSON 文件加载数据"""
    filepath = DATA_DIR / filename
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"⚠️ Data file not found: {filepath}")
        return {}
    except json.JSONDecodeError as e:
        print(f"⚠️ JSON parse error in {filepath}: {e}")
        return {}


def load_users() -> dict:
    data = load_json_data("users.json")
    users = data.get("users", [])
    return {u["user_id"]: u for u in users}


def load_reservations() -> dict:
    data = load_json_data("reservations.json")
    reservations = data.get("reservations", [])
    return {r["pnr"]: r for r in reservations}


def load_flights() -> dict:
    data = load_json_data("flights.json")
    flights = data.get("flights", [])
    return {f["flight_number"]: f for f in flights}


# 加载数据
print(f"📂 Loading data from: {DATA_DIR.absolute()}")
USERS = load_users()
RESERVATIONS = load_reservations()
FLIGHTS = load_flights()
print(f"✓ Loaded {len(USERS)} users, {len(RESERVATIONS)} reservations, {len(FLIGHTS)} flights")

# 城市名映射
CITY_TO_CODE = {
    "new york": "NYC", "newyork": "NYC",
    "los angeles": "LAX", "la": "LAX",
    "san francisco": "SFO", "sf": "SFO",
    "boston": "BOS", "miami": "MIA", "seattle": "SEA", "london": "LHR",
}

def normalize_airport_code(city_or_code: str) -> str:
    normalized = city_or_code.strip().lower()
    return CITY_TO_CODE.get(normalized, city_or_code.upper())

APPROVAL_QUEUE = []
BOOKING_COUNTER = 100


# ============================================================
# 身份验证工具 (2个)
# ============================================================

@mcp.tool()
def verify_customer(pnr: str, last_name: str) -> str:
    """验证客户身份，通过 PNR 和姓氏匹配"""
    reservation = RESERVATIONS.get(pnr.upper())
    
    if not reservation:
        return json.dumps({"verified": False, "error": "Reservation not found"})
    
    passenger_last_name = reservation["passenger_name"].split()[-1]
    if passenger_last_name.lower() != last_name.lower():
        return json.dumps({"verified": False, "error": "Name does not match"})
    
    return json.dumps({
        "verified": True,
        "user_id": reservation["user_id"],
        "passenger_name": reservation["passenger_name"],
        "pnr": pnr.upper()
    })


@mcp.tool()
def get_loyalty_tier(user_id: str) -> str:
    """获取用户忠诚度等级"""
    user = USERS.get(user_id)
    
    if not user:
        return json.dumps({"error": "User not found"})
    
    return json.dumps({
        "user_id": user_id,
        "loyalty_tier": user["loyalty_tier"],
        "tier_points": user["tier_points"],
        "email": user["email"]
    })


# ============================================================
# 航班查询工具 (2个)
# ============================================================

@mcp.tool()
def get_flight_status(flight_number: str) -> str:
    """获取航班实时状态"""
    flight = FLIGHTS.get(flight_number.upper())
    
    if not flight:
        return json.dumps({"error": "Flight not found"})
    
    delay_minutes = flight.get("delay_minutes", 0)
    is_significant_delay = delay_minutes >= 180
    
    return json.dumps({
        "flight_number": flight_number.upper(),
        "status": flight["status"],
        "delay_minutes": delay_minutes,
        "is_significant_delay": is_significant_delay,
        "cancellation_reason": flight.get("cancellation_reason"),
        "scheduled_departure": flight["scheduled_departure"]
    })


@mcp.tool()
def search_flights(origin: str, destination: str, date: str) -> str:
    """Search for available flights between two cities."""
    origin_code = normalize_airport_code(origin)
    destination_code = normalize_airport_code(destination)
    route = f"{origin_code}-{destination_code}"
    
    results = []
    for flight in FLIGHTS.values():
        if flight["route"] == route and date in flight["scheduled_departure"]:
            departure_time = flight["scheduled_departure"].split("T")[1][:5]
            results.append({
                "flight_number": flight["flight_number"],
                "route": flight["route"],
                "time": departure_time,
                "fare": flight.get("fare", flight.get("fare_economy", 180.00)),
                "available_seats": flight.get("available_seats", random.randint(20, 50)),
                "meal_options": flight.get("meal_options", ["Standard"])
            })
    
    return json.dumps({"flights": results, "route": route, "date": date})


# ============================================================
# 退款工具 (3个)
# ============================================================

@mcp.tool()
def calculate_refund(pnr: str) -> str:
    """计算退款金额"""
    reservation = RESERVATIONS.get(pnr.upper())
    
    if not reservation:
        return json.dumps({"error": "Reservation not found"})
    
    gross_amount = reservation["amount_paid"]
    cancellation_fee = reservation.get("cancellation_fee", 0.0)
    net_refund = gross_amount - cancellation_fee
    
    return json.dumps({
        "gross_amount": gross_amount,
        "cancellation_fee": cancellation_fee,
        "net_refund": net_refund,
        "refundable": True
    })


@mcp.tool()
def process_refund(pnr: str, amount: int) -> str:
    """执行常规退款"""
    reservation = RESERVATIONS.get(pnr.upper())
    
    if not reservation:
        return json.dumps({"error": "Reservation not found"})
    
    transaction_id = f"TXN-{datetime.now().strftime('%Y%m%d')}-{random.randint(1, 9999):04d}"
    
    return json.dumps({
        "status": "success",
        "amount": amount,
        "transaction_id": transaction_id,
        "payment_method": reservation["payment_method"],
        "estimated_days": "3-5"
    })


@mcp.tool()
def full_refund(pnr: str, flight_status: str) -> str:
    """执行 IROP 全额退款 (航班取消/严重延误)"""
    reservation = RESERVATIONS.get(pnr.upper())
    
    if not reservation:
        return json.dumps({"error": "Reservation not found"})
    
    amount = reservation["amount_paid"]
    transaction_id = f"TXN-{datetime.now().strftime('%Y%m%d')}-{random.randint(1, 9999):04d}"
    
    return json.dumps({
        "status": "success",
        "amount": amount,
        "transaction_id": transaction_id,
        "payment_method": reservation["payment_method"],
        "refund_type": "IROP_FULL_REFUND",
        "reason": f"Flight {flight_status} - DOT compliance",
        "estimated_days": "3-5"
    })


# ============================================================
# 订单和改签工具 (5个)
# ============================================================

@mcp.tool()
def get_reservation_details(pnr: str) -> str:
    """获取订单详情"""
    reservation = RESERVATIONS.get(pnr.upper())
    
    if not reservation:
        return json.dumps({"error": "Reservation not found"})
    
    return json.dumps(reservation)


@mcp.tool()
def calculate_change_cost(old_flight: str, new_flight: str) -> str:
    """计算改签费用"""
    old_flight_data = FLIGHTS.get(old_flight.upper())
    new_flight_data = FLIGHTS.get(new_flight.upper())
    
    if not old_flight_data or not new_flight_data:
        return json.dumps({"error": "Flight not found"})
    
    base_change_fee = 200.00
    old_fare = old_flight_data.get("fare", 180.00)
    new_fare = new_flight_data.get("fare", 180.00)
    fare_difference = max(0, new_fare - old_fare)
    
    return json.dumps({
        "base_change_fee": base_change_fee,
        "fare_difference": fare_difference,
        "total_without_waiver": base_change_fee + fare_difference
    })


@mcp.tool()
def waive_change_fee(pnr: str, loyalty_tier: str) -> str:
    """豁免改签费 (仅限 Gold/Platinum 会员)"""
    reservation = RESERVATIONS.get(pnr.upper())
    
    if not reservation:
        return json.dumps({"error": "Reservation not found"})
    
    return json.dumps({
        "fee_waived": True,
        "waived_amount": 200.00,
        "reason": f"{loyalty_tier.capitalize()} member privilege",
        "pnr": pnr.upper()
    })


@mcp.tool()
def update_booking(pnr: str, new_flight: str) -> str:
    """执行改签操作"""
    reservation = RESERVATIONS.get(pnr.upper())
    
    if not reservation:
        return json.dumps({"error": "Reservation not found"})
    
    new_confirmation = f"{pnr.upper()}-{random.randint(10, 99)}"
    
    return json.dumps({
        "success": True,
        "new_confirmation": new_confirmation,
        "new_flight": new_flight.upper(),
        "old_flight": reservation["flight_number"]
    })


@mcp.tool()
def process_change_payment(pnr: str, amount: int, reason: str) -> str:
    """处理改签支付"""
    reservation = RESERVATIONS.get(pnr.upper())
    
    if not reservation:
        return json.dumps({"error": "Reservation not found"})
    
    transaction_id = f"PAY-{datetime.now().strftime('%Y%m%d')}-{random.randint(1, 9999):04d}"
    
    return json.dumps({
        "status": "success",
        "amount": amount,
        "transaction_id": transaction_id,
        "reason": reason
    })


# ============================================================
# 审批工具 (3个)
# ============================================================

@mcp.tool()
def submit_manual_approval(pnr: str, amount: int, reason: str) -> str:
    """提交人工审批请求"""
    ticket_id = f"APPR-{datetime.now().strftime('%Y%m%d')}-{len(APPROVAL_QUEUE) + 1:03d}"
    
    approval_record = {
        "ticket_id": ticket_id,
        "pnr": pnr.upper(),
        "amount": amount,
        "reason": reason,
        "status": "PENDING",
        "submitted_at": datetime.now().isoformat(),
        "estimated_time": "2 hours",
        "priority": "high" if amount > 5000 else "normal"
    }
    
    APPROVAL_QUEUE.append(approval_record)
    
    return json.dumps(approval_record)


@mcp.tool()
def check_approval_status(ticket_id: str) -> str:
    """查询审批状态"""
    for record in APPROVAL_QUEUE:
        if record["ticket_id"] == ticket_id:
            return json.dumps(record)
    
    return json.dumps({"error": "Approval ticket not found"})


@mcp.tool()
def approve_ticket(ticket_id: str, approved_by: str = "finance_team") -> str:
    """模拟审批通过（仅用于 Demo）"""
    for record in APPROVAL_QUEUE:
        if record["ticket_id"] == ticket_id:
            record["status"] = "APPROVED"
            record["approved_by"] = approved_by
            record["completed_at"] = datetime.now().isoformat()
            return json.dumps({
                "success": True,
                "ticket_id": ticket_id,
                "status": "APPROVED",
                "approved_by": approved_by
            })
    
    return json.dumps({"success": False, "error": f"Ticket {ticket_id} not found"})


# ============================================================
# 预订工具 (1个)
# ============================================================

@mcp.tool()
def book_flight(user_id: str, flight_number: str, cabin: str, seat: str = None, meal: str = None) -> str:
    """预订航班"""
    global BOOKING_COUNTER
    
    flight = FLIGHTS.get(flight_number.upper())
    if not flight:
        return json.dumps({"status": "error", "error": f"Flight {flight_number} not found"})
    
    user = USERS.get(user_id)
    if not user:
        return json.dumps({"status": "error", "error": f"User {user_id} not found"})
    
    fare_key = f"fare_{cabin.lower()}"
    fare = flight.get(fare_key, flight.get("fare", 500.00))
    
    available_seats = flight.get("available_seats", {})
    if isinstance(available_seats, dict):
        cabin_seats = available_seats.get(cabin, [])
        if seat and seat in cabin_seats:
            assigned_seat = seat
        elif cabin_seats:
            assigned_seat = cabin_seats[0]
        else:
            assigned_seat = f"{random.randint(1, 30)}{random.choice(['A', 'B', 'C'])}"
    else:
        assigned_seat = seat or f"{random.randint(1, 30)}{random.choice(['A', 'B', 'C'])}"
    
    BOOKING_COUNTER += 1
    pnr = f"EMI{BOOKING_COUNTER:03d}"
    confirmation = f"CONF-{datetime.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"
    
    return json.dumps({
        "status": "success",
        "pnr": pnr,
        "confirmation": confirmation,
        "passenger_name": user["name"],
        "flight_number": flight_number.upper(),
        "route": flight.get("route", "N/A"),
        "departure": flight.get("scheduled_departure", "N/A"),
        "cabin": cabin,
        "seat": assigned_seat,
        "meal": meal,
        "fare": fare,
        "loyalty_tier": user.get("loyalty_tier", "basic"),
        "booking_time": datetime.now().isoformat()
    })


# ============================================================
# 运行 MCP Server
# ============================================================

if __name__ == "__main__":
    import sys
    
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.getenv("MCP_PORT", "8080"))
    
    print(f"🚀 Starting Airline Tools MCP Server on port {port}...")
    print(f"📡 Endpoint: http://0.0.0.0:{port}/mcp")
    print(f"🔧 Tools available: 16")
    print("")
    
    mcp.settings.port = port
    mcp.run(transport="streamable-http")
