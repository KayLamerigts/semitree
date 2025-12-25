from kaytree.graph.models import EventType, Role, Sex

# Known API source values (lowercase) -> our EventType
KNOWN_SOURCES: dict[EventType, list[str]] = {
  EventType.BIRTH: ["bs geboorte"],
  EventType.DEATH: ["bs overlijden"],
  EventType.MARRIAGE: ["bs huwelijk"],
}

# Known API event values (lowercase) -> our EventType
KNOWN_EVENTS: dict[EventType, list[str]] = {
  EventType.BIRTH: ["geboorte"],
  EventType.DEATH: ["overlijden"],
  EventType.MARRIAGE: ["huwelijk"],
}

# Known API relation values (lowercase) -> our Role
KNOWN_RELATIONS: dict[Role, list[str]] = {
  Role.CHILD: ["kind"],
  Role.FATHER: ["vader"],
  Role.MOTHER: ["moeder"],
  Role.DECEASED: ["overledene"],
  Role.GROOM: ["bruidegom"],
  Role.BRIDE: ["bruid"],
  Role.GROOM_FATHER: ["vader van de bruidegom"],
  Role.GROOM_MOTHER: ["moeder van de bruidegom"],
  Role.BRIDE_FATHER: ["vader van de bruid"],
  Role.BRIDE_MOTHER: ["moeder van de bruid"],
}

# Known API gender values (lowercase) -> our Sex
KNOWN_SEXES: dict[Sex, list[str]] = {
  Sex.MALE: ["man"],
  Sex.FEMALE: ["vrouw"],
}
