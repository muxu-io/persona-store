from pathlib import Path

from persona_core.parser import parse_persona_file
from persona_core.serialization import definition_to_persona, persona_to_definition

FIXTURE = Path(__file__).parent.parent / "fixtures" / "minimal_persona.md"


def test_definition_roundtrip_equals_parsed_persona():
    persona = parse_persona_file(FIXTURE)
    definition = persona_to_definition(persona)
    rebuilt = definition_to_persona(persona.persona_id, persona.spec_version, definition)
    assert rebuilt == persona


def test_definition_shape_has_four_top_level_keys():
    persona = parse_persona_file(FIXTURE)
    definition = persona_to_definition(persona)
    assert set(definition) == {"identity", "substrate", "self_concept", "traumas"}
    assert isinstance(definition["traumas"], list)
    assert isinstance(definition["substrate"], dict)
