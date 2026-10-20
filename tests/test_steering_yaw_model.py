from dataclasses import replace
import math
import numpy as np
import pytest
from mods.steering_yaw_model import Parameters,Observation,Evidence,GuardedYaw,Filter,input_reasons,target_yaw
from sim.steering_yaw import Reference,Scenario,simulate,reference_trace,profiles,bias_sweep,decision,stress_campaign,fault_suite


P=Parameters(536,1.05,1,15,2.69)


def observation(**changes):
    return replace(Observation(1000,960,950,536,36,'D',1,True),**changes)


def rig_evidence():
    # Synthetic test fixture only, never saved as device calibration.
    return Evidence('vehicle',True,True,True,True,True,True,True)


@pytest.mark.parametrize('speed',(0,5,20,80,120))
def test_straight_and_park_are_zero(speed):
    assert target_yaw(P,536,speed,'D')==0
    assert target_yaw(P,600,0,'P')==0


@pytest.mark.parametrize('word',(500,536,600,800))
def test_forward_reverse_and_left_right_are_not_aliased(word):
    rate=target_yaw(P,word,20,'D')
    assert target_yaw(P,word,20,'R')==-rate
    assert target_yaw(replace(P,word_left_sign=-1),word,20,'D')==pytest.approx(-rate)


def test_known_radius_kinematic_identity_and_degree_conversion():
    p=replace(P,word_zero=500,wheel_degrees_per_word=1.5,steering_ratio=15)
    assert target_yaw(p,600,36,'D')==pytest.approx(10/2.69*math.tan(math.radians(10)))


def test_understeer_reduces_high_speed_gain_not_forward_direction():
    p=replace(P,understeer_s2_per_m=.004)
    assert 0<target_yaw(p,550,100,'D')<target_yaw(P,550,100,'D')


@pytest.mark.parametrize('changes',[
    dict(word_zero=float('nan')),dict(wheel_degrees_per_word=0),dict(wheel_degrees_per_word=True),
    dict(word_left_sign=0),dict(word_left_sign=True),dict(steering_ratio=0),dict(wheelbase_m=0),
    dict(understeer_s2_per_m=-.01),dict(lag_s=-1),dict(deadband_words=float('inf'))])
def test_invalid_parameters_rejected(changes):
    with pytest.raises(ValueError):replace(P,**changes)


@pytest.mark.parametrize('word,speed,gear',[(0,20,'D'),(1080,20,'D'),(True,20,'D'),(540,float('nan'),'D'),
    (540,True,'D'),(540,-1,'D'),(540,256,'D'),(540,20,'N'),(540,20,'?'),(540,20,'P')])
def test_bad_source_or_unconfirmed_state_is_not_yaw(word,speed,gear):
    with pytest.raises(ValueError):target_yaw(P,word,speed,gear)


def test_stop_and_gear_change_do_not_replay_old_filter_rate():
    f=Filter(replace(P,lag_s=.1));f.step(1000,600,20,'D')
    assert f.step(1100,600,20,'D')>0
    assert f.step(1200,600,0,'P')==0
    assert f.step(1300,600,20,'R')<0
    with pytest.raises(ValueError):f.step(1300,600,20,'D')


@pytest.mark.parametrize('changes,reason',[
    (dict(generation=0),'old_session'),(dict(validated_channel5_frames=False),'unvalidated_frames'),
    (dict(ms=True),'invalid_monotonic_metadata'),(dict(speed_ms=1001),'stale_or_future_speed'),
    (dict(angle_ms=499),'stale_or_future_angle'),(dict(angle_ms=500),'unsynchronized_sources'),
    (dict(gear='N'),'unknown_gear'),(dict(gear='P'),'moving_park'),
    (dict(word=65535),'invalid_angle_word'),(dict(kmh=float('nan')),'invalid_speed')])
def test_bad_metadata_cannot_reach_candidate(changes,reason):
    result=GuardedYaw(P,rig_evidence(),1).evaluate(observation(**changes))
    assert result['yaw_rad_s'] is None and reason in result['reasons']
    assert result['packet'] is None and not result['sent']


def test_input_boundary_ages_and_skew():
    assert not input_reasons(observation(speed_ms=500,angle_ms=700),1)
    assert 'unsynchronized_sources' in input_reasons(observation(speed_ms=500,angle_ms=701),1)


@pytest.mark.parametrize('evidence',[Evidence(),replace(rig_evidence(),origin='simulation'),
    replace(rig_evidence(),angle_calibrated=False),replace(rig_evidence(),dynamics_validated=False),
    replace(rig_evidence(),axes_verified=False),replace(rig_evidence(),gyro_encoder_verified=False),
    replace(rig_evidence(),gyro_requested_same_session=False),replace(rig_evidence(),owner_transport_verified=False)])
def test_synthetic_success_never_grants_current_live_permission(evidence):
    result=GuardedYaw(P,evidence,1).evaluate(observation(word=540))
    assert result['yaw_rad_s'] is None and result['reasons']


def test_no_encoder_or_transport_even_with_synthetic_full_evidence_fixture():
    r=GuardedYaw(P,rig_evidence(),1).evaluate(observation(word=540))
    assert r['yaw_rad_s']>0 and r['modelled']
    assert r['packet'] is None and not r['sent']


def test_envelope_and_invalid_time_reset_filter():
    g=GuardedYaw(P,rig_evidence(),1)
    assert 'outside_speed_envelope' in g.evaluate(observation(kmh=121))['reasons']
    assert 'outside_lateral_envelope' in g.evaluate(observation(word=650,kmh=100))['reasons']
    assert g.evaluate(observation())['yaw_rad_s']==0
    assert 'invalid_model_step' in g.evaluate(observation())['reasons']


def test_independent_dynamic_reference_has_zero_equilibrium_and_left_symmetry():
    a=Scenario('a','test',40,6,20)
    _,left=reference_trace(a,Reference(),.02)
    _,right=reference_trace(replace(a,amplitude=-20),Reference(),.02)
    _,straight=reference_trace(replace(a,motion='straight'),Reference(),.02)
    assert np.max(np.abs(straight))==0 and np.max(left)>0
    assert np.allclose(left,-right,atol=1e-9)


def test_rk4_reference_time_step_convergence():
    a=Scenario('a','test',50,8,15,motion='slalom')
    t,r=reference_trace(a,Reference(),.02);ft,fr=reference_trace(a,Reference(),.01)
    assert max(abs(np.degrees(r-np.interp(t,ft,fr))))<.05


def test_changed_only_angle_cannot_be_treated_as_fresh_forever():
    a=Scenario('a','test',30,25,40)
    periodic,_=simulate(a,models={'candidate':profiles()['calibrated_dynamic']})
    changed,_=simulate(replace(a,angle_policy='changes-only'),models={'candidate':profiles()['calibrated_dynamic']})
    assert periodic['models']['candidate']['input_valid_fraction']>.9
    assert changed['models']['candidate']['input_valid_fraction']<.5


def test_bias_filter_cannot_solve_missing_physical_zero():
    cells=bias_sweep();zero=next(c for c in cells if c['kmh']==90 and c['residual_zero_words']==0)
    biased=next(c for c in cells if c['kmh']==90 and c['residual_zero_words']==.5)
    assert zero['yaw_only_path_error_m']==0 and biased['yaw_only_path_error_m']>5
    assert biased['heading_drift_deg']>3


def test_deadband_cannot_recover_unobservable_small_curve():
    p=profiles()['calibrated_dynamic'];q=replace(p,deadband_words=1)
    assert target_yaw(p,537,90,'D')>0 and target_yaw(q,537,90,'D')==0


def test_even_perfect_simulations_do_not_activate_unverified_car():
    nominal=[];campaign=dict(passed=48,trials=48)
    d=decision(nominal,campaign)
    assert not d['apply_to_firmware'] and not d['usable_for_current_live_carplay']
    assert 'angle_calibrated' in d['reasons'] and not d['gyro_advertised'] and d['packets_sent']==0


def test_stress_campaign_deterministic_and_explicitly_non_vehicle():
    a=stress_campaign(2,10);b=stress_campaign(2,10)
    assert a==b and a['trials']==2 and 'not a statistical' in a['interpretation']


@pytest.mark.parametrize('angle_hz',(5,25,50))
def test_subword_curve_and_straight_have_same_angle_words_but_different_yaw(angle_hz):
    a=Scenario('a','test',90,30,.45,angle_hz=angle_hz)
    moving,trace=simulate(a,models={'candidate':profiles()['calibrated_dynamic']})
    _,straight=simulate(replace(a,motion='straight'),models={'candidate':profiles()['calibrated_dynamic']})
    assert trace['words']==straight['words']
    assert max(abs(trace['reference']))>0 and max(abs(straight['reference']))==0
    assert moving['models']['candidate']['path_max_m']>5


def test_fault_suite_all_blocked_no_transport():
    r=fault_suite()
    assert r['blocked']==r['total']==18 and not any(f['sent'] for f in r['results'])
