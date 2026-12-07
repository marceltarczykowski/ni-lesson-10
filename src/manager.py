"""
Manager class for handling apartment management operations.
"""

from typing import List
from datetime import datetime

from src.models import (
    Apartment,
    Bill,
    Parameters,
    Tenant,
    ApartmentEvent,
    TenantBlacklistEntry,
    TenantSettlement,
    Transfer,
    ApartmentSettlement,
)


class Manager:
    """
    Manager class responsible for loading data and providing methods
    to manage apartments, tenants, transfers, bills, and apartment events.

    Attributes:
        parameters (Parameters): Configuration parameters for the manager.
        apartments (Dict[str, Apartment]): Dictionary of apartments indexed by key.
        tenants (Dict[str, Tenant]): Dictionary of tenants indexed by key.
        transfers (List[Transfer]): List of financial transfers.
        bills (List[Bill]): List of bills for apartments.
        tenants_blacklist (List[TenantBlacklistEntry]): List of blacklisted tenants.
        apartment_events (List[ApartmentEvent]): List of apartment-related events.
    """

    def __init__(self, parameters: Parameters):
        """
        Initialize the Manager with configuration parameters and load data.

        Args:
            parameters (Parameters): Configuration parameters including file paths and limits.

        Example:
            >>> from src.models import Parameters
            >>> manager = Manager(Parameters())
            >>> # or with custom parameters
            >>> params = Parameters(apartments_json_path="custom/path.json")
            >>> manager = Manager(params)
        """
        self.parameters = parameters

        self.apartments = {}
        self.tenants = {}
        self.transfers = []
        self.bills = []
        self.tenants_blacklist = []
        self.apartment_events = []

        self.load_data()

    def load_data(self):
        """Load data from JSON files specified in the parameters."""
        self.apartments = Apartment.from_json_file(self.parameters.apartments_json_path)
        self.tenants = Tenant.from_json_file(self.parameters.tenants_json_path)
        self.transfers = Transfer.from_json_file(self.parameters.transfers_json_path)
        self.bills = Bill.from_json_file(self.parameters.bills_json_path)
        self.tenants_blacklist = TenantBlacklistEntry.from_json_file(
            self.parameters.tenants_blacklist_json_path
        )

    def load_additional_data(self):
        """Load additional data such as apartment events from JSON files."""
        self.apartment_events = ApartmentEvent.from_json_file(
            self.parameters.apartment_events_json_path
        )

    def generate_apartment_events_report(
        self, apartment_key: str, only_unsolved: bool = True
    ) -> List[ApartmentEvent]:
        """
        Generate a report of apartment events for a given apartment key.

        Args:
            apartment_key (str): The unique key identifying the apartment.
            only_unsolved (bool): If True, return only unsolved events. Default is True.

        Returns:
            List[ApartmentEvent]: List of apartment events matching the criteria.

        Raises:
            ValueError: If the apartment key does not exist.

        Example:
            >>> manager = Manager(Parameters())
            >>> manager.load_additional_data()
            >>> events = manager.generate_apartment_events_report("APT001")
            >>> events = manager.generate_apartment_events_report("APT001", only_unsolved=False)
        """
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return [
            event
            for event in self.apartment_events
            if event.apartment == apartment_key
            and (not event.solved or not only_unsolved)
        ]

    def check_tenants_apartment_keys(self) -> bool:
        """
        Check if all tenants have valid apartment keys that exist in the apartments data.

        Returns:
            bool: True if all tenant apartment keys are valid, False otherwise.

        Example:
            >>> manager = Manager(Parameters())
            >>> if not manager.check_tenants_apartment_keys():
            >>>     print("Warning: Some tenants have invalid apartment keys")
        """
        for tenant in self.tenants.values():
            if tenant.apartment not in self.apartments:
                return False
        return True

    def get_apartment(self, apartment_key: str) -> Apartment | None:
        """
        Get an apartment by its key.

        Args:
            apartment_key (str): The unique key identifying the apartment.

        Returns:
            Apartment | None: The apartment object if found, None otherwise.

        Example:
            >>> manager = Manager(Parameters())
            >>> apt = manager.get_apartment("APT001")
            >>> if apt:
            >>>     print(f"{apt.name} at {apt.location}")
        """
        return self.apartments.get(apartment_key, None)

    def get_apartment_costs(
        self, apartment_key: str, year: int = None, month: int = None
    ) -> float | None:
        """
        Calculate the total costs for a given apartment, optionally filtered by year/month.

        Args:
            apartment_key (str): The unique key identifying the apartment.
            year (int, optional): The year for which to calculate costs. Default is None.
            month (int, optional): The month (1-12) for which to calculate costs. Default is None.

        Returns:
            float | None: The total costs in PLN, or None if apartment does not exist.

        Raises:
            ValueError: If month is not between 1 and 12.

        Example:
            >>> manager = Manager(Parameters())
            >>> total = manager.get_apartment_costs("APT001")
            >>> monthly = manager.get_apartment_costs("APT001", year=2023, month=6)
            >>> yearly = manager.get_apartment_costs("APT001", year=2023)
        """
        if month is not None and (month < 1 or month > 12):
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = 0.0
        for bill in self.bills:
            if (
                bill.apartment == apartment_key
                and (year is None or bill.settlement_year == year)
                and (month is None or bill.settlement_month == month)
            ):
                total_cost += bill.amount_pln
        return total_cost

    def get_settlement(
        self, apartment_key: str, year: int, month: int
    ) -> ApartmentSettlement | None:
        """
        Get the apartment settlement for a given apartment key, year, and month.

        Args:
            apartment_key (str): The unique key identifying the apartment.
            year (int): The year for which to calculate the balance.
            month (int): The month (1-12) for which to calculate the balance.

        Returns:
            ApartmentSettlement | None: The settlement object, or None if apartment does not exist.

        Raises:
            ValueError: If month is not between 1 and 12.

        Example:
            >>> manager = Manager(Parameters())
            >>> settlement = manager.get_settlement("APT001", year=2023, month=6)
            >>> print(settlement.total_due_pln)
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = self.get_apartment_costs(apartment_key, year, month)
        if total_cost is None:
            return None

        return ApartmentSettlement(
            key=f"{apartment_key}-{year}-{month}",
            apartment=apartment_key,
            year=year,
            month=month,
            total_due_pln=total_cost,
        )

    def create_tenants_settlements(
        self, apartment_settlement: ApartmentSettlement
    ) -> List[TenantSettlement] | None:
        """
        Create tenant settlements based on the apartment settlement.

        Args:
            apartment_settlement (ApartmentSettlement): The apartment settlement object.

        Returns:
            List[TenantSettlement] | None: List of tenant settlements, or None if apartment does not exist.

        Raises:
            ValueError: If month is not between 1 and 12.

        Example:
            >>> manager = Manager(Parameters())
            >>> apt_settlement = manager.get_settlement("APT001", 2023, 6)
            >>> tenant_settlements = manager.create_tenants_settlements(apt_settlement)
            >>> for ts in tenant_settlements:
            >>>     print(f"{ts.tenant}: {ts.total_due_pln} PLN")
        """
        if apartment_settlement.month < 1 or apartment_settlement.month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_settlement.apartment not in self.apartments:
            return None
        tenants_in_apartment = [
            tenant
            for tenant in self.tenants.values()
            if tenant.apartment == apartment_settlement.apartment
        ]
        if not tenants_in_apartment:
            return []

        return [
            TenantSettlement(
                tenant=tenant.name,
                apartment_settlement=apartment_settlement.key,
                month=apartment_settlement.month,
                year=apartment_settlement.year,
                total_due_pln=apartment_settlement.total_due_pln
                / len(tenants_in_apartment),
            )
            for tenant in tenants_in_apartment
        ]

    def get_debtors(self, apartment_key: str, year: int, month: int) -> List[str]:
        """
        Get a list of tenant names (debtors) for a given apartment key, year, and month.

        Args:
            apartment_key (str): The unique key identifying the apartment.
            year (int): The year for which to check debtors.
            month (int): The month (1-12) for which to check debtors.

        Returns:
            List[str]: List of tenant names who have outstanding debts.

        Raises:
            ValueError: If month is not between 1 and 12.

        Example:
            >>> manager = Manager(Parameters())
            >>> debtors = manager.get_debtors("APT001", year=2023, month=6)
            >>> print(f"Debtors: {', '.join(debtors)}")
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        output = []
        settlement = self.get_settlement(apartment_key, year, month)
        tenant_settlements = self.create_tenants_settlements(settlement)

        for tenant_settlement in tenant_settlements:
            tenant_transfers = [
                transfer
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant_settlement.tenant
                and transfer.settlement_year == year
                and transfer.settlement_month == month
            ]
            total_paid = sum(
                transfer.amount_pln
                for transfer in tenant_transfers
                if transfer.settlement_year == year
                and transfer.settlement_month == month
            )
            if total_paid < tenant_settlement.total_due_pln:
                output.append(tenant_settlement.tenant)
        return output

    def calculate_tax(self, year: int, month: int, tax_rate: float) -> float:
        """
        Calculate the tax amount based on the total income from transfers.

        Args:
            year (int): The year for which to calculate tax.
            month (int): The month for which to calculate tax.
            tax_rate (float): The tax rate as a decimal (e.g., 0.19 for 19%).

        Returns:
            float: The calculated tax amount.

        Example:
            >>> manager = Manager(Parameters())
            >>> tax = manager.calculate_tax(year=2023, month=6, tax_rate=0.19)
            >>> print(f"Tax: {tax} PLN")
        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year and transfer.settlement_month == month
        )
        return round(total_income * tax_rate, 0)

    def check_deposits(self) -> float:
        """
        Check if the total deposits from tenants cover the total due amounts.

        Returns:
            float: The difference between total deposits received and total deposits due.

        Example:
            >>> manager = Manager(Parameters())
            >>> diff = manager.check_deposits()
            >>> if diff < 0:
            >>>     print(f"Missing deposits: {-diff} PLN")
        """
        total_deposits = 0.0
        total_due = 0.0
        for _, tenant in self.tenants.items():
            total_deposits += sum(
                transfer.amount_pln
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant.name
                and transfer.type == "deposit"
            )
            total_due += tenant.deposit_pln

        return total_deposits - total_due

    def get_annual_balance(self, year: int) -> float:
        """
        Calculate the annual balance for a given year based on transfers and bills.

        Args:
            year (int): The year for which to calculate the balance.

        Returns:
            float: The annual balance.

        Example:
            >>> manager = Manager(Parameters())
            >>> balance = manager.get_annual_balance(year=2023)
            >>> print(f"Annual balance: {balance} PLN")
        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year
        )
        total_due = sum(
            bill.amount_pln for bill in self.bills if bill.settlement_year == year
        )
        return total_income - total_due

    def has_any_bills(self, apartment_key: str, year: int, month: int) -> bool:
        """
        Check if there are any bills for a given apartment key, year, and month.

        Args:
            apartment_key (str): The unique key identifying the apartment.
            year (int): The year to check for bills.
            month (int): The month (1-12) to check for bills.

        Returns:
            bool: True if any bills exist for the specified criteria, False otherwise.

        Raises:
            ValueError: If month is not between 1 and 12 or if apartment key does not exist.

        Example:
            >>> manager = Manager(Parameters())
            >>> if manager.has_any_bills("APT001", year=2023, month=6):
            >>>     print("Bills found for this period")
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return any(
            bill
            for bill in self.bills
            if bill.apartment == apartment_key
            and bill.settlement_year == year
            and bill.settlement_month == month
        )

    def check_transfers_amount_range(self) -> bool:
        """
        Check if all transfers have amounts within the specified range in parameters.

        Returns:
            bool: True if all transfers are within valid range, False otherwise.

        Example:
            >>> manager = Manager(Parameters())
            >>> if not manager.check_transfers_amount_range():
            >>>     print("Warning: Some transfers exceed allowed limits")
        """
        for transfer in self.transfers:
            if (
                transfer.amount_pln > self.parameters.max_transfer_pln
                or transfer.amount_pln < -self.parameters.max_refund_pln
            ):
                return False
        return True

    def check_tenant_blacklist(self, tenant_name: str) -> bool:
        """
        Check if a tenant is in the blacklist.

        Args:
            tenant_name (str): The name of the tenant to check.

        Returns:
            bool: True if tenant is blacklisted, False otherwise.

        Example:
            >>> manager = Manager(Parameters())
            >>> if manager.check_tenant_blacklist("Jan Kowalski"):
            >>>     print("Tenant is blacklisted")
        """
        return any(
            entry for entry in self.tenants_blacklist if entry.tenant == tenant_name
        )

    def check_transfers_tenant(self) -> bool:
        """
        Check if all transfers are associated with valid tenants and their agreement dates.

        Returns:
            bool: True if all transfers are valid, False otherwise.

        Example:
            >>> manager = Manager(Parameters())
            >>> if not manager.check_transfers_tenant():
            >>>     print("Warning: Invalid transfers detected")
        """
        for transfer in self.transfers:
            if transfer.tenant not in self.tenants:
                return False
            if (
                transfer.settlement_year is not None
                and transfer.settlement_month is not None
            ):
                agreement_from = self.tenants[transfer.tenant].date_agreement_from
                agreement_from = datetime.strptime(agreement_from, "%Y-%m-%d").date()
                agreement_to = self.tenants[transfer.tenant].date_agreement_to
                agreement_to = datetime.strptime(agreement_to, "%Y-%m-%d").date()
                if (transfer.settlement_year < agreement_from.year) or (
                    transfer.settlement_year > agreement_to.year
                ):
                    return False

        return True
