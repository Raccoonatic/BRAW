# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    base.py                                        ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:47:34 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:50:49 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Standard data structures and adapter contract for router integrations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any

from braw.core.network import NetworkSnapshot


@dataclass(frozen=True)
class RouterInfo:
    """Identity and detected management ports of the local gateway router."""

    gateway_ip: str | None
    mac_address: str | None
    manufacturer: str
    model: str
    admin_url: str | None
    open_ports: list[int]
    detected_protocols: list[str]


@dataclass(frozen=True)
class RouterTaskStatus:
    """Independent status for either DHCP reservation or Router DNS distribution."""

    status: str  # "Working", "Needs attention", "Not configured", "Unsupported", "Failed"
    automated: bool
    summary: str


@dataclass(frozen=True)
class ManualStep:
    """One beginner-friendly manual instruction tailored to the user's network."""

    step_number: int
    title: str
    instruction: str


@dataclass(frozen=True)
class RouterAssessment:
    """Complete router capability & setup report saved to router.json."""

    timestamp_utc: str
    adapter_name: str
    support_level: str  # "Level 1: Full", "Level 2: Partial", or "Level 3: Manual"
    requires_auth: bool
    router: RouterInfo
    dhcp_reservation: RouterTaskStatus
    dns_distribution: RouterTaskStatus
    manual_steps: list[ManualStep]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RouterAdapter(ABC):
    """Blueprint every router plugin (manual or vendor-automated) must implement."""

    name: str = "base"
    support_level: str = "Level 3: Manual"
    requires_auth: bool = False

    @abstractmethod
    def matches(self, router: RouterInfo) -> bool:
        """Return True if this adapter can handle the detected router."""

    @abstractmethod
    def assess(self, router: RouterInfo, network: NetworkSnapshot) -> RouterAssessment:
        """Inspect router capabilities and return current task states & next steps."""
