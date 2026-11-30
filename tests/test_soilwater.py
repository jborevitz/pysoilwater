"""Tests for the soil water column.

The band tests exist because collapsing the three bands into one is the
specific error this package was written to prevent.
"""

import numpy as np
import pytest

from pysoilwater import (BAGNALL_2022_MULTIPLIER, CarbonEffect, LitterLayer,
                         MINASNY_2018, Profile, RepellencyModel,
                         anchor_to_classes, bounds_with_depth, from_slga,
                         saxton_rawls, terrain_index)


# -- retention ---------------------------------------------------------
def test_bands_partition_the_porosity():
    p = Profile(0.469, 0.216, 0.087, depth_m=0.15)
    assert p.drainable + p.plant_available + p.theta_wp == pytest.approx(p.theta_sat)


def test_event_room_exceeds_plant_store():
    """The error that motivated the package: AWC understates event room."""
    p = Profile(0.469, 0.216, 0.087, depth_m=0.15)
    assert p.room_mm("wilting") > p.plant_store_mm()
    assert p.room_mm("wilting") == pytest.approx(57.3, abs=0.1)
    assert p.room_mm("field_capacity") == pytest.approx(37.95, abs=0.1)
    assert p.plant_store_mm() == pytest.approx(19.35, abs=0.1)


def test_room_from_saturation_is_zero():
    p = Profile(0.45, 0.25, 0.10, depth_m=0.3)
    assert p.room_mm("saturation") == pytest.approx(0.0)


def test_room_accepts_explicit_water_content():
    p = Profile(0.45, 0.25, 0.10, depth_m=0.2)
    assert p.room_mm(0.35) == pytest.approx(0.10 * 200.0)


def test_room_never_negative_when_wetter_than_saturation():
    p = Profile(0.45, 0.25, 0.10, depth_m=0.2)
    assert p.room_mm(0.50) == pytest.approx(0.0)


def test_band_ordering_is_enforced():
    with pytest.raises(ValueError):
        Profile(0.20, 0.30, 0.10, depth_m=0.1)
    with pytest.raises(ValueError):
        Profile(0.40, 0.10, 0.20, depth_m=0.1)


def test_profile_accepts_arrays():
    p = Profile(np.full(4, 0.45), np.full(4, 0.25), np.full(4, 0.10), 0.2)
    assert p.room_mm("wilting").shape == (4,)


def test_from_slga_porosity_tracks_bulk_density():
    p = from_slga(dul=0.25, l15=0.10, bdw=1.4)
    assert p.theta_sat == pytest.approx(1.0 - 1.4 / 2.65)
    denser = from_slga(dul=0.25, l15=0.10, bdw=1.6)
    assert denser.theta_sat < p.theta_sat


def test_saxton_rawls_sand_drains_faster_than_clay():
    _, k_sand = saxton_rawls(sand=0.85, clay=0.05)
    _, k_clay = saxton_rawls(sand=0.15, clay=0.55)
    assert k_sand > k_clay


def test_with_depth_scales_linearly():
    p = Profile(0.45, 0.25, 0.10, depth_m=0.1)
    assert p.with_depth(0.3).room_mm("wilting") == pytest.approx(
        3.0 * p.room_mm("wilting"))


# -- carbon ------------------------------------------------------------
def test_carbon_lifts_saturation_more_than_field_capacity():
    """The published slopes, used only where porosity is not measured."""
    assert MINASNY_2018["sat"] - MINASNY_2018["fc"] > 0
    base = Profile(0.45, 0.25, 0.10, depth_m=0.15)
    eff = CarbonEffect(adjust_saturation=True, threshold_g_kg=0.0,
                       texture_scaling=False)
    out = eff.apply(base, soc_g_kg=20.0, soc_reference_g_kg=10.0)
    assert out.drainable > base.drainable


def test_carbon_slope_matches_published_value():
    base = Profile(0.45, 0.25, 0.10, depth_m=1.0)
    eff = CarbonEffect(adjust_saturation=True, threshold_g_kg=0.0,
                       texture_scaling=False)
    out = eff.apply(base, soc_g_kg=10.0)  # +1% SOC
    assert (out.theta_sat - base.theta_sat) == pytest.approx(0.0295)
    assert (out.theta_fc - base.theta_fc) == pytest.approx(0.0161)
    assert (out.theta_wp - base.theta_wp) == pytest.approx(0.0017)


def test_room_gain_per_percent_carbon_at_title_depth():
    """2.78 mm per 100 mm, so 4.17 mm over the 0.15 m title median.

    The upper bound on what carbon can do, available only where porosity is
    free to rise; with a measured bulk density the gain is zero and the
    sponge gains instead (see ``test_store_gain_per_percent_carbon``).
    """
    base = Profile(0.45, 0.25, 0.10, depth_m=0.15)
    eff = CarbonEffect(adjust_saturation=True, threshold_g_kg=0.0,
                       texture_scaling=False)
    out = eff.apply(base, soc_g_kg=10.0)
    gain = out.room_mm("wilting") - base.room_mm("wilting")
    assert gain == pytest.approx(4.17, abs=0.01)


def test_threshold_suppresses_effect_in_poor_soil():
    base = Profile(0.45, 0.25, 0.10, depth_m=0.15)
    eff = CarbonEffect(threshold_g_kg=10.0, texture_scaling=False)
    out = eff.apply(base, soc_g_kg=8.0, soc_reference_g_kg=4.0)
    assert out.theta_sat == pytest.approx(base.theta_sat)


def test_multiplier_spans_the_published_disagreement():
    assert BAGNALL_2022_MULTIPLIER == pytest.approx(2.586, abs=0.01)
    base = Profile(0.45, 0.25, 0.10, depth_m=0.15)
    lo = CarbonEffect(multiplier=1.0, adjust_saturation=True,
                      threshold_g_kg=0.0, texture_scaling=False)
    hi = CarbonEffect(multiplier=BAGNALL_2022_MULTIPLIER, adjust_saturation=True,
                      threshold_g_kg=0.0, texture_scaling=False)
    g_lo = lo.apply(base, 10.0).room_mm("wilting") - base.room_mm("wilting")
    g_hi = hi.apply(base, 10.0).room_mm("wilting") - base.room_mm("wilting")
    assert g_hi / g_lo == pytest.approx(BAGNALL_2022_MULTIPLIER, abs=0.01)


def test_texture_scaling_favours_sand_over_clay():
    eff = CarbonEffect(threshold_g_kg=0.0, texture_scaling=True)
    sandy = eff.scale(20.0, 10.0, clay=0.05)
    clayey = eff.scale(20.0, 10.0, clay=0.55)
    assert sandy > clayey


def test_texture_scaling_requires_clay():
    with pytest.raises(ValueError):
        CarbonEffect().scale(20.0, 10.0)


def test_carbon_preserves_band_ordering_at_extremes():
    base = Profile(0.98, 0.97, 0.96, depth_m=0.1)
    out = CarbonEffect(threshold_g_kg=0.0, texture_scaling=False).apply(
        base, soc_g_kg=200.0)
    assert out.theta_sat >= out.theta_fc >= out.theta_wp
    assert out.theta_sat <= 1.0


# -- repellency --------------------------------------------------------
def test_wet_soil_is_wettable_and_dry_soil_is_repellent():
    m = RepellencyModel(0.18, 0.23, severity=0.55)
    assert bool(m.is_repellent(0.05)) is True
    assert bool(m.is_repellent(0.30)) is False


def test_factor_bounds():
    m = RepellencyModel(0.18, 0.23, severity=0.55)
    assert m.factor(0.30) == pytest.approx(1.0)
    assert m.factor(0.02) == pytest.approx(0.45)


def test_hysteresis_makes_history_matter_inside_the_zone():
    """Same water content, two states: the summer-storm mechanism."""
    m = RepellencyModel(0.18, 0.23, severity=0.55, hysteresis=True)
    m.step(0.02)                      # dried out over summer
    dry_path = float(m.factor(0.20))  # rewetting into the zone
    m.reset()
    m.step(0.30)                      # wet winter profile
    wet_path = float(m.factor(0.20))  # drying into the zone
    assert dry_path < wet_path


def test_without_hysteresis_state_is_single_valued():
    m = RepellencyModel(0.18, 0.23, severity=0.55, hysteresis=False)
    m.step(0.02)
    a = float(m.factor(0.21))
    m.reset()
    m.step(0.30)
    assert float(m.factor(0.21)) == pytest.approx(a)


def test_zero_severity_is_a_no_op():
    m = RepellencyModel(0.18, 0.23, severity=0.0)
    assert m.factor(0.01) == pytest.approx(1.0)


def test_bounds_fall_with_depth():
    lo_s, hi_s = bounds_with_depth(0.0125)
    lo_d, hi_d = bounds_with_depth(0.1775)
    assert lo_s > lo_d and hi_s > hi_d
    assert (hi_s - lo_s) > (hi_d - lo_d)   # the zone narrows too


def test_from_vegetation_tree_litter_beats_grass_on_sand():
    m_tree = RepellencyModel.from_vegetation(sand_fraction=0.8, tree_fraction=1.0)
    m_grass = RepellencyModel.from_vegetation(sand_fraction=0.8, tree_fraction=0.0)
    assert m_tree.severity > m_grass.severity


def test_from_vegetation_clay_surface_is_barely_repellent():
    sandy = RepellencyModel.from_vegetation(0.9, 1.0).severity
    clayey = RepellencyModel.from_vegetation(0.1, 1.0).severity
    assert sandy > clayey


def test_invalid_bounds_and_severity_rejected():
    with pytest.raises(ValueError):
        RepellencyModel(0.30, 0.20)
    with pytest.raises(ValueError):
        RepellencyModel(0.18, 0.23, severity=1.5)


def test_repellency_works_on_arrays():
    m = RepellencyModel(0.18, 0.23, severity=np.array([0.2, 0.8]))
    f = m.step(np.array([0.01, 0.01]))
    assert f.shape == (2,)
    assert f[0] > f[1]


# -- thickness ---------------------------------------------------------
def test_index_high_in_concave_gentle_ground():
    curv = np.array([-1.0, 0.0, 1.0])
    slope = np.array([0.6, 0.3, 0.05])
    idx = terrain_index(curv, slope)
    assert idx[2] > idx[1] > idx[0]


def test_index_weight_bounds_checked():
    with pytest.raises(ValueError):
        terrain_index(np.zeros(3), np.zeros(3), w_curvature=1.5)


def test_anchoring_reproduces_its_anchors():
    rng = np.random.default_rng(0)
    idx = rng.random(10000)
    anchors = [(5, 0.07), (50, 0.15), (95, 0.40)]
    d = anchor_to_classes(idx, anchors)
    for pct, depth in anchors:
        assert np.percentile(d, pct) == pytest.approx(depth, abs=0.005)


def test_anchoring_is_monotone():
    idx = np.linspace(0, 1, 500)
    d = anchor_to_classes(idx, [(5, 0.07), (50, 0.15), (95, 0.40)])
    assert np.all(np.diff(d) >= -1e-12)


def test_anchor_depths_must_increase():
    with pytest.raises(ValueError):
        anchor_to_classes(np.linspace(0, 1, 100), [(5, 0.4), (95, 0.1)])


# -- carbon: saturation is not adjusted by default ---------------------
def test_saturation_untouched_by_default():
    """Porosity from a measured bulk density already carries the carbon."""
    base = Profile(0.469, 0.216, 0.087, depth_m=0.15)
    out = CarbonEffect(threshold_g_kg=0.0, texture_scaling=False).apply(
        base, soc_g_kg=10.0)
    assert out.theta_sat == pytest.approx(base.theta_sat)
    assert out.theta_fc > base.theta_fc


def test_saturation_shifts_only_when_asked():
    base = Profile(0.469, 0.216, 0.087, depth_m=0.15)
    out = CarbonEffect(adjust_saturation=True, threshold_g_kg=0.0,
                       texture_scaling=False).apply(base, soc_g_kg=10.0)
    assert (out.theta_sat - base.theta_sat) == pytest.approx(0.0295)


def test_carbon_moves_room_from_draining_to_holding():
    """With porosity fixed, carbon converts drainable space into sponge."""
    base = Profile(0.469, 0.216, 0.087, depth_m=0.15)
    out = CarbonEffect(threshold_g_kg=0.0, texture_scaling=False).apply(
        base, soc_g_kg=10.0)
    assert out.plant_available > base.plant_available
    assert out.drainable < base.drainable
    assert (out.drainable + out.plant_available + out.theta_wp
            == pytest.approx(base.theta_sat))


def test_store_gain_per_percent_carbon():
    """1.44 mm per 100 mm, so 2.16 mm over the 0.15 m title median."""
    base = Profile(0.469, 0.216, 0.087, depth_m=0.15)
    eff = CarbonEffect(threshold_g_kg=0.0, texture_scaling=False)
    assert eff.store_gain_mm(base, soc_g_kg=10.0) == pytest.approx(2.16, abs=0.01)


# -- litter ------------------------------------------------------------
def test_litter_capacity_scales_with_mass():
    assert LitterLayer(mass_t_ha=10.0).capacity_mm > LitterLayer(mass_t_ha=2.0).capacity_mm


def test_litter_intercepts_a_small_event_entirely():
    lay = LitterLayer(mass_t_ha=5.0, capacity_mm_per_t_ha=0.4)  # 2 mm store
    through, _ = lay.step(rainfall_mm=1.5)
    assert through == pytest.approx(0.0)
    assert lay.water_mm == pytest.approx(1.5)


def test_litter_passes_the_excess_of_a_large_event():
    lay = LitterLayer(mass_t_ha=5.0, capacity_mm_per_t_ha=0.4)
    through, _ = lay.step(rainfall_mm=10.0)
    assert through == pytest.approx(8.0)


def test_partial_cover_lets_rain_past():
    lay = LitterLayer(mass_t_ha=5.0, cover_fraction=0.5)
    through, _ = lay.step(rainfall_mm=1.0)
    assert through == pytest.approx(0.5)


def test_dry_litter_throttles_infiltration_wet_litter_does_not():
    """The shield and the valve pulling opposite ways."""
    dry = LitterLayer(mass_t_ha=5.0, water_mm=0.0)
    wet = LitterLayer(mass_t_ha=5.0, water_mm=2.0)
    assert dry.infiltration_factor(1.0) < wet.infiltration_factor(1.0)


def test_litter_shields_a_sealing_surface():
    lay = LitterLayer(mass_t_ha=5.0, water_mm=2.0)   # wet, valve fully open
    assert lay.infiltration_factor(sealing_susceptibility=1.0) > 1.0
    assert lay.infiltration_factor(sealing_susceptibility=0.0) == pytest.approx(1.0)


def test_bare_ground_has_no_shield_and_no_valve():
    bare = LitterLayer(mass_t_ha=0.0, cover_fraction=0.0)
    assert bare.infiltration_factor(1.0) == pytest.approx(1.0)


def test_litter_evaporates_between_events():
    lay = LitterLayer(mass_t_ha=5.0)
    lay.step(rainfall_mm=2.0)
    lay.step(rainfall_mm=0.0, evaporation_mm=1.5)
    assert lay.water_mm == pytest.approx(0.5)
    lay.step(rainfall_mm=0.0, evaporation_mm=10.0)
    assert lay.water_mm == pytest.approx(0.0)   # cannot go negative


def test_litter_validation():
    with pytest.raises(ValueError):
        LitterLayer(mass_t_ha=-1.0)
    with pytest.raises(ValueError):
        LitterLayer(cover_fraction=1.5)
    with pytest.raises(ValueError):
        LitterLayer(shield=2.0)
