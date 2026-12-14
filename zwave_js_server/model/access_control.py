"""Shared models and API wrapper for endpoint access-control support."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, NotRequired, Self, TypedDict, cast

from ..const.command_class.access_control import (
    AssignCredentialResult,
    SetCredentialResult,
    SetUserResult,
    UserCredentialLearnStatus,
    UserCredentialRule,
    UserCredentialType,
    UserCredentialUserType,
)
from ..util.helpers import (
    BufferObjectDataType,
    buffer_object_to_bytes,
    bytes_to_buffer_object,
)
from .value import SupervisionResult, parse_supervision_result

if TYPE_CHECKING:
    from .endpoint import Endpoint


def serialize_credential_data(data: str | bytes) -> str | BufferObjectDataType:
    """Serialize a credential payload for websocket transport."""
    if isinstance(data, bytes):
        return bytes_to_buffer_object(data)
    return data


def deserialize_credential_data(
    data: str | BufferObjectDataType | None,
) -> str | bytes | None:
    """Deserialize a credential payload from websocket transport."""
    if data is None:
        return None
    if isinstance(data, str):
        return data
    return buffer_object_to_bytes(data)


class UserCredentialCapabilityDataType(TypedDict):
    """Represent a credential capability payload."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/cc/src/lib/_Types.ts#L1763-L1779
    numberOfCredentialSlots: int
    minCredentialLength: int
    maxCredentialLength: int
    maxCredentialHashLength: int
    supportsCredentialLearn: bool
    # Only included when supportsCredentialLearn is true
    credentialLearnRecommendedTimeout: NotRequired[int]
    credentialLearnNumberOfSteps: NotRequired[int]


@dataclass
class UserCredentialCapability:
    """Credential capability for a single credential type."""

    number_of_credential_slots: int
    min_credential_length: int
    max_credential_length: int
    max_credential_hash_length: int
    supports_credential_learn: bool
    credential_learn_recommended_timeout: int | None = None
    credential_learn_number_of_steps: int | None = None

    @classmethod
    def from_dict(cls, data: UserCredentialCapabilityDataType) -> Self:
        """Return capability from serialized data."""
        return cls(
            number_of_credential_slots=data["numberOfCredentialSlots"],
            min_credential_length=data["minCredentialLength"],
            max_credential_length=data["maxCredentialLength"],
            max_credential_hash_length=data["maxCredentialHashLength"],
            supports_credential_learn=data["supportsCredentialLearn"],
            credential_learn_recommended_timeout=data.get(
                "credentialLearnRecommendedTimeout"
            ),
            credential_learn_number_of_steps=data.get("credentialLearnNumberOfSteps"),
        )

    def to_dict(self) -> UserCredentialCapabilityDataType:
        """Return serialized capability data."""
        data: UserCredentialCapabilityDataType = {
            "numberOfCredentialSlots": self.number_of_credential_slots,
            "minCredentialLength": self.min_credential_length,
            "maxCredentialLength": self.max_credential_length,
            "maxCredentialHashLength": self.max_credential_hash_length,
            "supportsCredentialLearn": self.supports_credential_learn,
        }
        if self.credential_learn_recommended_timeout is not None:
            data["credentialLearnRecommendedTimeout"] = (
                self.credential_learn_recommended_timeout
            )
        if self.credential_learn_number_of_steps is not None:
            data["credentialLearnNumberOfSteps"] = self.credential_learn_number_of_steps
        return data


class UserCapabilitiesDataType(TypedDict):
    """Represent user capabilities payload."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/node/feature-apis/AccessControl.ts#L37-L43
    maxUsers: int
    supportedUserTypes: list[UserCredentialUserType]
    supportedCredentialRules: list[UserCredentialRule]
    supportsUsersWithoutCredentials: bool
    maxUserNameLength: NotRequired[int]


@dataclass
class UserCapabilities:
    """User-related capabilities for an access-control endpoint."""

    max_users: int
    supported_user_types: list[UserCredentialUserType] = field(default_factory=list)
    max_user_name_length: int | None = None
    supported_credential_rules: list[UserCredentialRule] = field(default_factory=list)
    supports_users_without_credentials: bool = False

    @classmethod
    def from_dict(cls, data: UserCapabilitiesDataType) -> Self:
        """Return user capabilities from serialized data."""
        return cls(
            max_users=data["maxUsers"],
            supported_user_types=[
                UserCredentialUserType(user_type)
                for user_type in data.get("supportedUserTypes", [])
            ],
            max_user_name_length=data.get("maxUserNameLength"),
            supported_credential_rules=[
                UserCredentialRule(rule)
                for rule in data.get("supportedCredentialRules", [])
            ],
            supports_users_without_credentials=data.get(
                "supportsUsersWithoutCredentials", False
            ),
        )

    def to_dict(self) -> UserCapabilitiesDataType:
        """Return serialized user capabilities."""
        data: UserCapabilitiesDataType = {
            "maxUsers": self.max_users,
            "supportedUserTypes": list(self.supported_user_types),
            "supportedCredentialRules": list(self.supported_credential_rules),
            "supportsUsersWithoutCredentials": (
                self.supports_users_without_credentials
            ),
        }
        if self.max_user_name_length is not None:
            data["maxUserNameLength"] = self.max_user_name_length
        return data


class CredentialCapabilitiesDataType(TypedDict):
    """Represent credential capabilities payload."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/node/feature-apis/AccessControl.ts#L45-L57
    supportedCredentialTypes: dict[str, UserCredentialCapabilityDataType]
    supportsAdminCode: bool
    supportsAdminCodeDeactivation: bool
    supportsCredentialAssignment: bool


@dataclass
class CredentialCapabilities:
    """Credential-related capabilities for an access-control endpoint."""

    supported_credential_types: dict[UserCredentialType, UserCredentialCapability] = (
        field(default_factory=dict)
    )
    supports_admin_code: bool = False
    supports_admin_code_deactivation: bool = False
    supports_credential_assignment: bool = False

    @classmethod
    def from_dict(cls, data: CredentialCapabilitiesDataType) -> Self:
        """Return credential capabilities from serialized data."""
        supported_credential_types = {
            UserCredentialType(
                int(credential_type)
            ): UserCredentialCapability.from_dict(capability)
            for credential_type, capability in data.get(
                "supportedCredentialTypes", {}
            ).items()
        }
        return cls(
            supported_credential_types=supported_credential_types,
            supports_admin_code=data.get("supportsAdminCode", False),
            supports_admin_code_deactivation=data.get(
                "supportsAdminCodeDeactivation", False
            ),
            supports_credential_assignment=data.get(
                "supportsCredentialAssignment", False
            ),
        )

    def to_dict(self) -> CredentialCapabilitiesDataType:
        """Return serialized credential capabilities."""
        return {
            "supportedCredentialTypes": {
                str(int(credential_type)): capability.to_dict()
                for credential_type, capability in self.supported_credential_types.items()
            },
            "supportsAdminCode": self.supports_admin_code,
            "supportsAdminCodeDeactivation": self.supports_admin_code_deactivation,
            "supportsCredentialAssignment": self.supports_credential_assignment,
        }


class UserDataDataType(TypedDict):
    """Represent access-control user payload."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/node/feature-apis/AccessControl.ts#L59-L66
    userId: int
    active: bool
    userType: UserCredentialUserType
    userName: NotRequired[str]
    credentialRule: NotRequired[UserCredentialRule]
    expiringTimeoutMinutes: NotRequired[int]


@dataclass
class UserData:
    """User data returned by endpoint access-control commands."""

    user_id: int
    active: bool
    user_type: UserCredentialUserType
    user_name: str | None = None
    credential_rule: UserCredentialRule | None = None
    expiring_timeout_minutes: int | None = None

    @classmethod
    def from_dict(cls, data: UserDataDataType) -> Self:
        """Return user data from serialized payload."""
        return cls(
            user_id=data["userId"],
            active=data.get("active", False),
            user_type=UserCredentialUserType(data.get("userType", 0)),
            user_name=data.get("userName"),
            credential_rule=(
                UserCredentialRule(credential_rule)
                if (credential_rule := data.get("credentialRule")) is not None
                else None
            ),
            expiring_timeout_minutes=data.get("expiringTimeoutMinutes"),
        )

    def to_dict(self) -> UserDataDataType:
        """Return serialized user payload."""
        data: UserDataDataType = {
            "userId": self.user_id,
            "active": self.active,
            "userType": self.user_type,
        }
        if self.user_name is not None:
            data["userName"] = self.user_name
        if self.credential_rule is not None:
            data["credentialRule"] = self.credential_rule
        if self.expiring_timeout_minutes is not None:
            data["expiringTimeoutMinutes"] = self.expiring_timeout_minutes
        return data


class SetUserOptionsDataType(TypedDict):
    """Represent serialized set-user options."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/node/feature-apis/AccessControl.ts#L75-L81
    active: NotRequired[bool]
    userType: NotRequired[UserCredentialUserType]
    userName: NotRequired[str]
    credentialRule: NotRequired[UserCredentialRule]
    expiringTimeoutMinutes: NotRequired[int]


@dataclass
class SetUserOptions:
    """Options for creating or updating a user."""

    active: bool | None = None
    user_type: UserCredentialUserType | None = None
    user_name: str | None = None
    credential_rule: UserCredentialRule | None = None
    expiring_timeout_minutes: int | None = None

    def to_dict(self) -> SetUserOptionsDataType:
        """Return serialized set-user options."""
        data: SetUserOptionsDataType = {}
        if self.active is not None:
            data["active"] = self.active
        if self.user_type is not None:
            data["userType"] = self.user_type
        if self.user_name is not None:
            data["userName"] = self.user_name
        if self.credential_rule is not None:
            data["credentialRule"] = self.credential_rule
        if self.expiring_timeout_minutes is not None:
            data["expiringTimeoutMinutes"] = self.expiring_timeout_minutes
        return data


class AddUserCredentialDataType(TypedDict):
    """Represent a credential serialized for an add-user command."""

    credentialType: UserCredentialType
    credentialSlot: int
    data: str | BufferObjectDataType


@dataclass
class AddUserCredential:
    """Credential to write together with a new user via add_user."""

    credential_type: UserCredentialType
    credential_slot: int
    data: str | bytes

    def to_dict(self) -> AddUserCredentialDataType:
        """Return the serialized credential for an add-user command."""
        return {
            "credentialType": self.credential_type,
            "credentialSlot": self.credential_slot,
            "data": serialize_credential_data(self.data),
        }


class CredentialDataDataType(TypedDict):
    """Represent access-control credential payload."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/node/feature-apis/AccessControl.ts#L68-L73
    userId: int
    type: UserCredentialType
    slot: int
    data: NotRequired[str | BufferObjectDataType]


@dataclass
class CredentialData:
    """Credential data returned by endpoint access-control commands."""

    user_id: int
    type: UserCredentialType
    slot: int
    data: str | bytes | None = None

    @classmethod
    def from_dict(cls, data: CredentialDataDataType) -> Self:
        """Return credential data from serialized payload."""
        return cls(
            user_id=data["userId"],
            type=UserCredentialType(data["type"]),
            slot=data["slot"],
            data=deserialize_credential_data(data.get("data")),
        )

    def to_dict(self) -> CredentialDataDataType:
        """Return serialized credential payload."""
        data: CredentialDataDataType = {
            "userId": self.user_id,
            "type": self.type,
            "slot": self.slot,
        }
        if self.data is not None:
            data["data"] = serialize_credential_data(self.data)
        return data


class AddUserResultDataType(TypedDict):
    """Represent the result of an add-user command."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/node/feature-apis/AccessControl.ts#L99-L108
    user: SetUserResult
    credential: NotRequired[SetCredentialResult]


@dataclass
class AddUserResult:
    """Result of an add-user command.

    Mirrors zwave-js's ``addUser`` return value: the result of adding the user
    and, when a credential was provided, the result of writing it.
    """

    user: SetUserResult
    credential: SetCredentialResult | None = None

    @classmethod
    def from_dict(cls, data: AddUserResultDataType) -> Self:
        """Return add-user result from serialized payload."""
        credential = data.get("credential")
        return cls(
            user=SetUserResult(data["user"]),
            credential=(
                SetCredentialResult(credential) if credential is not None else None
            ),
        )

    def to_dict(self) -> AddUserResultDataType:
        """Return the serialized add-user result."""
        data: AddUserResultDataType = {"user": self.user}
        if self.credential is not None:
            data["credential"] = self.credential
        return data


class UserDeletedArgsDataType(TypedDict):
    """Represent access-control user deleted event args."""

    userId: int


@dataclass
class UserDeletedArgs:
    """Args for access-control user deleted events."""

    user_id: int

    @classmethod
    def from_dict(cls, data: UserDeletedArgsDataType) -> Self:
        """Return user deleted args from serialized payload."""
        return cls(user_id=data["userId"])

    def to_dict(self) -> UserDeletedArgsDataType:
        """Return serialized user deleted args."""
        return {"userId": self.user_id}


class CredentialChangedArgsDataType(TypedDict):
    """Represent access-control credential changed event args."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/node/_Types.ts#L252-L257
    userId: int
    credentialType: UserCredentialType
    credentialSlot: int
    data: NotRequired[str | BufferObjectDataType]


@dataclass
class CredentialChangedArgs:
    """Args for access-control credential add/modify events."""

    user_id: int
    credential_type: UserCredentialType
    credential_slot: int
    data: str | bytes | None = None

    @classmethod
    def from_dict(cls, data: CredentialChangedArgsDataType) -> Self:
        """Return credential changed args from serialized payload."""
        return cls(
            user_id=data["userId"],
            credential_type=UserCredentialType(data["credentialType"]),
            credential_slot=data["credentialSlot"],
            data=deserialize_credential_data(data.get("data")),
        )

    def to_dict(self) -> CredentialChangedArgsDataType:
        """Return serialized credential changed args."""
        data: CredentialChangedArgsDataType = {
            "userId": self.user_id,
            "credentialType": self.credential_type,
            "credentialSlot": self.credential_slot,
        }
        if self.data is not None:
            data["data"] = serialize_credential_data(self.data)
        return data


class CredentialDeletedArgsDataType(TypedDict):
    """Represent access-control credential deleted event args."""

    userId: int
    credentialType: UserCredentialType
    credentialSlot: int


@dataclass
class CredentialDeletedArgs:
    """Args for access-control credential deleted events."""

    user_id: int
    credential_type: UserCredentialType
    credential_slot: int

    @classmethod
    def from_dict(cls, data: CredentialDeletedArgsDataType) -> Self:
        """Return credential deleted args from serialized payload."""
        return cls(
            user_id=data["userId"],
            credential_type=UserCredentialType(data["credentialType"]),
            credential_slot=data["credentialSlot"],
        )

    def to_dict(self) -> CredentialDeletedArgsDataType:
        """Return serialized credential deleted args."""
        return {
            "userId": self.user_id,
            "credentialType": self.credential_type,
            "credentialSlot": self.credential_slot,
        }


class CredentialLearnProgressArgsDataType(TypedDict):
    """Represent access-control credential learn progress event args."""

    userId: int
    credentialType: UserCredentialType
    credentialSlot: int
    stepsRemaining: int
    status: UserCredentialLearnStatus


@dataclass
class CredentialLearnProgressArgs:
    """Args for access-control credential learn progress events."""

    user_id: int
    credential_type: UserCredentialType
    credential_slot: int
    steps_remaining: int
    status: UserCredentialLearnStatus

    @classmethod
    def from_dict(cls, data: CredentialLearnProgressArgsDataType) -> Self:
        """Return credential learn progress args from serialized payload."""
        return cls(
            user_id=data["userId"],
            credential_type=UserCredentialType(data["credentialType"]),
            credential_slot=data["credentialSlot"],
            steps_remaining=data["stepsRemaining"],
            status=UserCredentialLearnStatus(data["status"]),
        )

    def to_dict(self) -> CredentialLearnProgressArgsDataType:
        """Return serialized credential learn progress args."""
        return {
            "userId": self.user_id,
            "credentialType": self.credential_type,
            "credentialSlot": self.credential_slot,
            "stepsRemaining": self.steps_remaining,
            "status": self.status,
        }


class CredentialLearnCompletedArgsDataType(TypedDict):
    """Represent access-control credential learn completed event args."""

    userId: int
    credentialType: UserCredentialType
    credentialSlot: int
    status: UserCredentialLearnStatus
    success: bool


@dataclass
class CredentialLearnCompletedArgs:
    """Args for access-control credential learn completed events."""

    user_id: int
    credential_type: UserCredentialType
    credential_slot: int
    status: UserCredentialLearnStatus
    success: bool

    @classmethod
    def from_dict(cls, data: CredentialLearnCompletedArgsDataType) -> Self:
        """Return credential learn completed args from serialized payload."""
        return cls(
            user_id=data["userId"],
            credential_type=UserCredentialType(data["credentialType"]),
            credential_slot=data["credentialSlot"],
            status=UserCredentialLearnStatus(data["status"]),
            success=data["success"],
        )

    def to_dict(self) -> CredentialLearnCompletedArgsDataType:
        """Return serialized credential learn completed args."""
        return {
            "userId": self.user_id,
            "credentialType": self.credential_type,
            "credentialSlot": self.credential_slot,
            "status": self.status,
            "success": self.success,
        }


class AccessControlAPI:
    """Access-control command API wrapper for a single endpoint.

    Schema 48+. Obtain via :attr:`Endpoint.access_control` or
    :attr:`Node.access_control` (root endpoint shortcut).
    """

    def __init__(self, endpoint: Endpoint) -> None:
        """Initialize the API wrapper for the given endpoint."""
        self._endpoint = endpoint

    async def is_supported(self) -> bool:
        """Return whether the endpoint supports access-control methods."""
        result = await self._endpoint.async_send_command(
            "access_control.is_supported",
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        return cast(bool, result["supported"])

    async def get_user_capabilities_cached(self) -> UserCapabilities:
        """Return cached user capabilities for access control."""
        result = await self._endpoint.async_send_command(
            "access_control.get_user_capabilities_cached",
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        capabilities = result["capabilities"]
        assert capabilities is not None
        return UserCapabilities.from_dict(cast(UserCapabilitiesDataType, capabilities))

    async def get_credential_capabilities_cached(
        self,
    ) -> CredentialCapabilities:
        """Return cached credential capabilities for access control."""
        result = await self._endpoint.async_send_command(
            "access_control.get_credential_capabilities_cached",
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        capabilities = result["capabilities"]
        assert capabilities is not None
        return CredentialCapabilities.from_dict(
            cast(CredentialCapabilitiesDataType, capabilities)
        )

    async def get_user(self, user_id: int) -> UserData | None:
        """Return fresh data for a single access-control user."""
        result = await self._endpoint.async_send_command(
            "access_control.get_user",
            userId=user_id,
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        if (user := result.get("user")) is None:
            return None
        return UserData.from_dict(cast(UserDataDataType, user))

    async def get_user_cached(self, user_id: int) -> UserData | None:
        """Return cached data for a single access-control user."""
        result = await self._endpoint.async_send_command(
            "access_control.get_user_cached",
            userId=user_id,
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        if (user := result.get("user")) is None:
            return None
        return UserData.from_dict(cast(UserDataDataType, user))

    async def get_users(self) -> list[UserData]:
        """Return fresh data for all configured access-control users."""
        result = await self._endpoint.async_send_command(
            "access_control.get_users",
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        users = result["users"]
        assert users is not None
        return [UserData.from_dict(cast(UserDataDataType, user)) for user in users]

    async def get_users_cached(self) -> list[UserData]:
        """Return cached data for all configured access-control users."""
        result = await self._endpoint.async_send_command(
            "access_control.get_users_cached",
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        users = result["users"]
        assert users is not None
        return [UserData.from_dict(cast(UserDataDataType, user)) for user in users]

    async def set_user(self, user_id: int, options: SetUserOptions) -> SetUserResult:
        """Create or update an access-control user."""
        result = await self._endpoint.async_send_command(
            "access_control.set_user",
            userId=user_id,
            options=options.to_dict(),
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        return SetUserResult(result["result"])

    async def add_user(
        self,
        user_id: int,
        options: SetUserOptions,
        credential: AddUserCredential | None = None,
    ) -> AddUserResult:
        """Create a new user, optionally writing a credential in the same call.

        On devices using User Code CC, users and credentials cannot be stored
        separately, so ``credential`` is required there.
        """
        cmd_kwargs: dict[str, Any] = {}
        if credential is not None:
            cmd_kwargs["credential"] = credential.to_dict()
        result = await self._endpoint.async_send_command(
            "access_control.add_user",
            userId=user_id,
            options=options.to_dict(),
            require_schema=49,
            wait_for_result=True,
            **cmd_kwargs,
        )
        assert result is not None
        return AddUserResult.from_dict(cast(AddUserResultDataType, result["result"]))

    async def delete_user(self, user_id: int) -> SetUserResult:
        """Delete an access-control user."""
        result = await self._endpoint.async_send_command(
            "access_control.delete_user",
            userId=user_id,
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        return SetUserResult(result["result"])

    async def delete_all_users(self) -> SetUserResult:
        """Delete all configured access-control users."""
        result = await self._endpoint.async_send_command(
            "access_control.delete_all_users",
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        return SetUserResult(result["result"])

    async def get_credential(
        self,
        credential_type: UserCredentialType,
        credential_slot: int,
    ) -> CredentialData | None:
        """Return fresh data for a single access-control credential."""
        result = await self._endpoint.async_send_command(
            "access_control.get_credential",
            credentialType=credential_type,
            credentialSlot=credential_slot,
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        if (credential := result.get("credential")) is None:
            return None
        return CredentialData.from_dict(cast(CredentialDataDataType, credential))

    async def get_credential_cached(
        self,
        credential_type: UserCredentialType,
        credential_slot: int,
    ) -> CredentialData | None:
        """Return cached data for a single access-control credential."""
        result = await self._endpoint.async_send_command(
            "access_control.get_credential_cached",
            credentialType=credential_type,
            credentialSlot=credential_slot,
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        if (credential := result.get("credential")) is None:
            return None
        return CredentialData.from_dict(cast(CredentialDataDataType, credential))

    async def get_credentials(self, user_id: int) -> list[CredentialData]:
        """Return fresh data for all credentials assigned to a user."""
        result = await self._endpoint.async_send_command(
            "access_control.get_credentials",
            userId=user_id,
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        credentials = result["credentials"]
        assert credentials is not None
        return [
            CredentialData.from_dict(cast(CredentialDataDataType, credential))
            for credential in credentials
        ]

    async def get_credentials_cached(self, user_id: int) -> list[CredentialData]:
        """Return cached data for all credentials assigned to a user."""
        result = await self._endpoint.async_send_command(
            "access_control.get_credentials_cached",
            userId=user_id,
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        credentials = result["credentials"]
        assert credentials is not None
        return [
            CredentialData.from_dict(cast(CredentialDataDataType, credential))
            for credential in credentials
        ]

    async def get_credentials_by_type(
        self, credential_type: UserCredentialType
    ) -> list[CredentialData]:
        """Return fresh data for all credentials of the given type."""
        result = await self._endpoint.async_send_command(
            "access_control.get_credentials_by_type",
            credentialType=credential_type,
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        credentials = result["credentials"]
        assert credentials is not None
        return [
            CredentialData.from_dict(cast(CredentialDataDataType, credential))
            for credential in credentials
        ]

    async def get_credentials_by_type_cached(
        self, credential_type: UserCredentialType
    ) -> list[CredentialData]:
        """Return cached data for all credentials of the given type."""
        result = await self._endpoint.async_send_command(
            "access_control.get_credentials_by_type_cached",
            credentialType=credential_type,
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        credentials = result["credentials"]
        assert credentials is not None
        return [
            CredentialData.from_dict(cast(CredentialDataDataType, credential))
            for credential in credentials
        ]

    async def get_all_credentials(self) -> list[CredentialData]:
        """Return fresh data for all credentials regardless of type or user."""
        result = await self._endpoint.async_send_command(
            "access_control.get_all_credentials",
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        credentials = result["credentials"]
        assert credentials is not None
        return [
            CredentialData.from_dict(cast(CredentialDataDataType, credential))
            for credential in credentials
        ]

    async def get_all_credentials_cached(self) -> list[CredentialData]:
        """Return cached data for all credentials regardless of type or user."""
        result = await self._endpoint.async_send_command(
            "access_control.get_all_credentials_cached",
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        credentials = result["credentials"]
        assert credentials is not None
        return [
            CredentialData.from_dict(cast(CredentialDataDataType, credential))
            for credential in credentials
        ]

    async def assign_credential(
        self,
        credential_type: UserCredentialType,
        credential_slot: int,
        destination_user_id: int,
    ) -> AssignCredentialResult:
        """Reassign an existing credential to a different user."""
        result = await self._endpoint.async_send_command(
            "access_control.assign_credential",
            credentialType=credential_type,
            credentialSlot=credential_slot,
            destinationUserId=destination_user_id,
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        return AssignCredentialResult(result["result"])

    async def set_credential(
        self,
        user_id: int,
        credential_type: UserCredentialType,
        credential_slot: int,
        data: str | bytes,
    ) -> SetCredentialResult:
        """Create or update an access-control credential."""
        result = await self._endpoint.async_send_command(
            "access_control.set_credential",
            userId=user_id,
            credentialType=credential_type,
            credentialSlot=credential_slot,
            data=serialize_credential_data(data),
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        return SetCredentialResult(result["result"])

    async def delete_credential(
        self,
        user_id: int,
        credential_type: UserCredentialType,
        credential_slot: int,
    ) -> SetCredentialResult:
        """Delete an access-control credential."""
        result = await self._endpoint.async_send_command(
            "access_control.delete_credential",
            userId=user_id,
            credentialType=credential_type,
            credentialSlot=credential_slot,
            require_schema=48,
            wait_for_result=True,
        )
        assert result is not None
        return SetCredentialResult(result["result"])

    async def start_credential_learn(
        self,
        user_id: int,
        credential_type: UserCredentialType,
        credential_slot: int,
        timeout: int | None = None,
    ) -> SupervisionResult | None:
        """Start learning mode for an access-control credential."""
        cmd_kwargs: dict[str, Any] = {}
        if timeout is not None:
            cmd_kwargs["timeout"] = timeout
        result = await self._endpoint.async_send_command(
            "access_control.start_credential_learn",
            userId=user_id,
            credentialType=credential_type,
            credentialSlot=credential_slot,
            require_schema=48,
            wait_for_result=None,
            **cmd_kwargs,
        )
        return parse_supervision_result(result)

    async def cancel_credential_learn(self) -> SupervisionResult | None:
        """Cancel any active credential learn operation."""
        result = await self._endpoint.async_send_command(
            "access_control.cancel_credential_learn",
            require_schema=48,
            wait_for_result=None,
        )
        return parse_supervision_result(result)

    async def get_admin_code(self) -> str | None:
        """Return the configured admin code for access control."""
        result = await self._endpoint.async_send_command(
            "access_control.get_admin_code",
            require_schema=48,
            wait_for_result=True,
        )
        assert result
        return cast(str | None, result.get("code"))

    async def set_admin_code(self, code: str) -> SupervisionResult | None:
        """Set the admin code for access control."""
        result = await self._endpoint.async_send_command(
            "access_control.set_admin_code",
            code=code,
            require_schema=48,
            wait_for_result=None,
        )
        return parse_supervision_result(result)
