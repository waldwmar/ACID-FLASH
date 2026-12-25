"""Policy-aware operation planning; no destructive or security-bypass execution."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional
from .models import DeviceIdentity, ServiceCapability
from .profiles import DeviceProfile


class PlanStatus(str, Enum):
    READY = "ready"
    NEEDS_AUTHORIZATION = "needs_authorization"
    BLOCKED = "blocked"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class OperationRequest:
    capability: ServiceCapability
    user_authorized: bool = False
    owner_attested: bool = False
    preserve_user_data: bool = True


@dataclass(frozen=True)
class OperationPlan:
    status: PlanStatus
    capability: ServiceCapability
    summary: str
    prerequisites: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


class OperationPlanner:
    RESTRICTED = {ServiceCapability.SCREEN_LOCK_RECOVERY, ServiceCapability.FRP_RECOVERY}
    DESTRUCTIVE = {ServiceCapability.FIRMWARE_FLASH, ServiceCapability.BOOTLOADER_UNLOCK}

    def plan(self, identity: DeviceIdentity, profile: Optional[DeviceProfile],
             request: OperationRequest) -> OperationPlan:
        if profile is None or request.capability not in profile.capabilities:
            return OperationPlan(PlanStatus.UNSUPPORTED, request.capability,
                                 "No verified profile advertises this operation.")
        if request.capability in self.RESTRICTED:
            return OperationPlan(PlanStatus.BLOCKED, request.capability,
                "Lock-screen and FRP bypass are not implemented.",
                warnings=("Use owner credentials or the manufacturer's authorized recovery process.",))
        if request.capability in self.DESTRUCTIVE and not (request.owner_attested and request.user_authorized):
            return OperationPlan(PlanStatus.NEEDS_AUTHORIZATION, request.capability,
                "Explicit device-owner and operation confirmation required.",
                prerequisites=("Confirm device ownership/authorization", "Create and verify a backup",
                               "Verify exact model and firmware compatibility"),
                warnings=("This operation can erase user data or make the device unbootable.",))
        return OperationPlan(PlanStatus.READY, request.capability,
            "Read-only planning checks passed; execution requires a separately verified adapter.",
            prerequisites=("Re-check live device identity", "Record operation log"))
