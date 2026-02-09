"""
Mock数据加载器
从JSON文件加载测试数据到内存
"""

import json
from pathlib import Path
from typing import Dict, List, Optional
from loguru import logger


class MockDataLoader:
    """Mock数据加载器"""

    def __init__(self, data_dir: str = "data"):
        """
        初始化数据加载器

        Args:
            data_dir: 数据文件目录路径
        """
        self.data_dir = Path(data_dir)
        self.users: List[Dict] = []
        self.reservations: List[Dict] = []
        self.flights: List[Dict] = []

        self._load_all_data()

    def _load_all_data(self):
        """加载所有JSON数据文件"""
        try:
            # 加载用户数据
            with open(self.data_dir / "users.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                self.users = data["users"]
                logger.info(f"✓ Loaded user data: {len(self.users)} records")

            # 加载订单数据
            with open(self.data_dir / "reservations.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                self.reservations = data["reservations"]
                logger.info(f"✓ Loaded reservation data: {len(self.reservations)} records")

            # 加载航班数据
            with open(self.data_dir / "flights.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                self.flights = data["flights"]
                logger.info(f"✓ Loaded flight data: {len(self.flights)} records")

            # 加载Policy配置
            with open(self.data_dir / "policy_config.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                self.policies = data["policies"]
                logger.info(f"✓ Loaded policy config: {len(self.policies)} rules")

        except FileNotFoundError as e:
            logger.error(f"Data file not found: {e}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            raise

    def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        """根据用户ID获取用户信息"""
        for user in self.users:
            if user["user_id"] == user_id:
                return user
        return None

    def get_reservation_by_pnr(self, pnr: str) -> Optional[Dict]:
        """根据PNR获取订单信息"""
        for reservation in self.reservations:
            if reservation["pnr"] == pnr:
                return reservation
        return None

    def get_flight_by_number(self, flight_number: str) -> Optional[Dict]:
        """根据航班号获取航班信息"""
        for flight in self.flights:
            if flight["flight_number"] == flight_number:
                return flight
        return None

    def search_flights_by_route_date(self, route: str, date: str) -> List[Dict]:
        """根据航线和日期搜索航班"""
        results = []
        for flight in self.flights:
            if flight["route"] == route:
                if date in flight["scheduled_departure"]:
                    results.append(flight)
        return results

    def get_policy_config(self, policy_name: str) -> Optional[Dict]:
        """获取Policy配置"""
        return self.policies.get(policy_name)


# 全局单例
_mock_db = None


def get_mock_db() -> MockDataLoader:
    """获取Mock数据库单例"""
    global _mock_db
    if _mock_db is None:
        _mock_db = MockDataLoader()
    return _mock_db
