"""Approved, explicit requirements for the v1 beam capability envelope."""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from uyan.beams.structural import Case, INBOARD, MODEL, prepare, resolve_region

LEGACY_BEAM_MODEL = "ideal_clamp_end_force_linear_elastic"
BeamModel = Literal[LEGACY_BEAM_MODEL, MODEL]
REGION_FIELDS = ("load_region", "support_region")


class CantileverSpec(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True, allow_inf_nan=False)

    family: Literal['rectangular_cantilever']
    units: Literal['mm_N_MPa']
    length_mm: float = Field(gt=0, le=10000)
    width_mm: float = Field(gt=0, le=1000)
    height_mm: float = Field(gt=0, le=1000)
    dimensional_tolerance_mm: float = Field(ge=0.00001, le=0.1)
    youngs_modulus_mpa: float = Field(gt=0, le=10000000)
    allowable_stress_mpa: float = Field(gt=0, le=100000)
    tip_force_n: float = Field(gt=0, le=100000000)
    max_tip_deflection_mm: float = Field(gt=0, le=100)
    material_reference: str = Field(min_length=1, max_length=240)
    assumptions: BeamModel
    load_region: str | None = Field(default=None, min_length=1, max_length=64)
    support_region: str | None = Field(default=None, min_length=1, max_length=64)

    @model_serializer(mode='wrap')
    def omit_absent_regions(self, serialize):
        return omit_absent_regions(serialize(self))


    @model_validator(mode='after')
    def supported_envelope(self):
        if max(self.width_mm, self.height_mm) > self.length_mm / 10:
            raise ValueError('Beam requires length >= 10 times both section dimensions')
        if self.dimensional_tolerance_mm > min(self.width_mm, self.height_mm) / 100:
            raise ValueError('Dimensional tolerance exceeds 1 percent of the section')
        if self.max_tip_deflection_mm > self.length_mm * 0.02:
            raise ValueError('Deflection requirement must remain within 2 percent of span')
        if not self.material_reference.strip():
            raise ValueError('A user-approved material/allowable reference is required')
        for role in ('load', 'support'):
            ref = getattr(self, role + '_region')
            if self.assumptions == MODEL:
                resolve_region(role, ref)
            elif ref is not None:
                raise ValueError('Named boundary regions require the named-regions beam model')
        if self.assumptions == MODEL and self.support_region == INBOARD:
            if 0.75 * self.length_mm < 10 * self.height_mm:
                raise ValueError('Free span must be at least ten times the bending depth')
        return self


def omit_absent_regions(payload):
    for name in REGION_FIELDS:
        if payload.get(name) is None:
            payload.pop(name, None)
    return payload


def structural_inputs(spec):
    """Canonical idealized geometry, used after confirming the delivered prism by native reread."""
    return prepare(Case(
        span_m=spec.length_mm / 1000, width_m=spec.width_mm / 1000, depth_m=spec.height_mm / 1000,
        youngs_modulus_pa=spec.youngs_modulus_mpa * 1e6, force_n=spec.tip_force_n,
        load_region=spec.load_region, support_region=spec.support_region, units='SI'))


def canonical_spec(spec: CantileverSpec) -> str:
    return json.dumps(spec.model_dump(mode='json'), sort_keys=True, separators=(',', ':'), allow_nan=False)


def specification_digest(spec: CantileverSpec) -> str:
    return hashlib.sha256(canonical_spec(spec).encode()).hexdigest()
