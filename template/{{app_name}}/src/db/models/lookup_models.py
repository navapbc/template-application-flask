from sqlalchemy.orm import Mapped, mapped_column

from src.constants.lookup_constants import RoleType
from src.db.models.base import Base, TimestampMixin
from src.db.models.lookup.lookup import Lookup, LookupConfig, LookupStr
from src.db.models.lookup.lookup_registry import LookupRegistry
from src.db.models.lookup.lookup_table import LookupTable

#######################################################
# LookupConfig mappings
#
# Put all mappings of lookup values to their DB integer
# representations in this section
#######################################################

ROLE_TYPE_CONFIG: LookupConfig[RoleType] = LookupConfig([
    LookupStr(RoleType.USER, 1),
    LookupStr(RoleType.ADMIN, 2),
])


class BaseLookupTable(LookupTable, Base):
    """
    Base lookup table class that includes the AppSchemaTable as well
    so that the tables end up in the grantor schema.
    """

    __abstract__ = True


#######################################################
# Lookup Tables
#
# Put all lookup table definitions in this section and
# connect them to the lookup configurations defined above
#######################################################


@LookupRegistry.register_lookup(ROLE_TYPE_CONFIG)
class LkRoleType(BaseLookupTable, TimestampMixin):
    __tablename__ = "lk_user_type"

    role_type_id: Mapped[int] = mapped_column(primary_key=True)
    description: Mapped[str]

    @classmethod
    def from_lookup(cls, lookup: Lookup) -> LkRoleType:
        return LkRoleType(role_type_id=lookup.lookup_val, description=lookup.get_description())
