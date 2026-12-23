# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    manual.py                                      ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:49:39 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:50:46 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Level 3 guided manual router assistant and router manager entry point."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from braw.core.network import NetworkSnapshot
from braw.core.system import write_json_atomic
from braw.routers.base import (
    ManualStep,
    RouterAdapter,
    RouterAssessment,
    RouterInfo,
    RouterTaskStatus,
)
from braw.routers.discovery import discover_router


class ManualRouterAdapter(RouterAdapter):
    """Safe fallback adapter that guides the user with exact IP and MAC values."""

    name = "manual-assistant"
    support_level = "Level 3: Manual"
    requires_auth = False

    def matches(self, router: RouterInfo) -> bool:
        return True

    def assess(self, router: RouterInfo, network: NetworkSnapshot) -> RouterAssessment:
        pi_ip = network.ipv4_address or "<RASPBERRY_PI_IP>"
        pi_mac = network.mac_address or "<RASPBERRY_PI_MAC>"
        router_url = router.admin_url or "your router's admin page (usually http://192.168.1.1)"

        # Check if the Pi is already receiving itself as a DNS server.
        dns_points_to_pi = bool(
            network.ipv4_address and network.ipv4_address in network.ipv4_dns_servers
        )

        dhcp_status = RouterTaskStatus(
            status="Needs attention",
            automated=False,
            summary=(
                f"Reserve {pi_ip} for MAC {pi_mac} in your router so the Pi's IP never changes."
            ),
        )

        if dns_points_to_pi:
            dns_status = RouterTaskStatus(
                status="Working",
                automated=False,
                summary=f"Network DNS already references Pi-hole ({pi_ip}).",
            )
        else:
            dns_status = RouterTaskStatus(
                status="Not configured",
                automated=False,
                summary=f"Set your router's DHCP Primary DNS server to {pi_ip}.",
            )

        steps = [
            ManualStep(
                step_number=1,
                title="Open your router's admin page",
                instruction=(
                    f"Open {router_url} in a browser on your computer and log in "
                    "using the admin credentials printed on your router sticker."
                ),
            ),
            ManualStep(
                step_number=2,
                title="Create a DHCP Reservation (keep the Pi's IP permanent)",
                instruction=(
                    "Look for 'DHCP Reservation', 'Static Lease', or 'Address Reservation' "
                    f"under LAN / Network settings. Assign IP {pi_ip} to MAC address {pi_mac}."
                ),
            ),
            ManualStep(
                step_number=3,
                title="Point your network's DNS to Pi-hole",
                instruction=(
                    "In your router's LAN / DHCP settings (not WAN if possible), set the "
                    f"Primary DNS Server to {pi_ip}. Leave Secondary DNS blank (or repeat {pi_ip}) "
                    "so devices do not bypass Pi-hole."
                ),
            ),
            ManualStep(
                step_number=4,
                title="Reconnect devices & verify",
                instruction=(
                    "Save your router settings, toggle Wi-Fi off/on on a phone or laptop, "
                    "and click 'Run Diagnostic Check' in BRAW to confirm ads are being filtered."
                ),
            ),
        ]

        warnings: list[str] = []
        if network.ipv6_dns_detected:
            warnings.append(
                "An IPv6 DNS server was detected on your network. If ads still appear after "
                "Step 3, check your router's IPv6 DNS settings or read BRAW's IPv6 FAQ article."
            )
        if network.interface_kind == "wifi":
            warnings.append(
                "The Raspberry Pi is currently on Wi-Fi. Plugging in Ethernet is strongly "
                "recommended for lower DNS latency and higher reliability."
            )

        return RouterAssessment(
            timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            adapter_name=self.name,
            support_level=self.support_level,
            requires_auth=self.requires_auth,
            router=router,
            dhcp_reservation=dhcp_status,
            dns_distribution=dns_status,
            manual_steps=steps,
            warnings=warnings,
        )


def get_registered_adapters() -> list[RouterAdapter]:
    """Return router adapters in priority order (Phase 2 vendor adapters go before manual)."""
    return [ManualRouterAdapter()]


def assess_router(
    network: NetworkSnapshot,
    *,
    probe_ports: bool = True,
    adapters: list[RouterAdapter] | None = None,
) -> RouterAssessment:
    """Discover the gateway router, select the best adapter, and assess both router tasks."""
    router_info = discover_router(network.gateway_ip, probe_ports=probe_ports)
    candidates = adapters if adapters is not None else get_registered_adapters()

    for adapter in candidates:
        if adapter.matches(router_info):
            return adapter.assess(router_info, network)

    return ManualRouterAdapter().assess(router_info, network)


def save_router_assessment(assessment: RouterAssessment, config_dir: Path) -> Path:
    """Persist router.json atomically into BRAW's config directory."""
    target = config_dir / "router.json"
    write_json_atomic(target, assessment.to_dict(), mode=0o644)
    return target
