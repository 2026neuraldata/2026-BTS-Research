"""Conservative provider-neutral address response gate; no live API or persistence.
Synthetic test coordinates are never facility data. A match is an address candidate, not a verified facility.
"""
import math, unicodedata

def norm(s):
    return ' '.join(unicodedata.normalize('NFKC',s or '').split())

def evaluate(row, response=None, *, provider=None, checked_at=None, provider_error=False):
    result=dict(facility_id=row['facility_id'],status='not_requested',latitude=None,longitude=None,crs='EPSG:4326',provider=provider,query_address=row['query_address'] or None,matched_address=None,checked_at=checked_at,precision=None,facility_location_verified=False,verification_evidence=None,reason=None)
    def reject(status, reason):
        result.update(status=status,reason=reason);return result
    if row['preflight_status']!='eligible_on_demand' or not row['query_address'].strip():
        return reject('manual_review_required','preflight_address_review')
    if provider_error:return reject('provider_error','provider_request_failed')
    if response is None:return result
    # Adapter must set complete=True only for a fully enumerated response, and exact_address_type=True
    # only for a detailed parcel/road address (not an administrative representative point).
    if not response.get('complete'):return reject('ambiguous','incomplete_candidate_set')
    docs=response.get('candidates',[])
    if not docs:return reject('no_match','no_candidates')
    if len(docs)!=1:return reject('ambiguous','multiple_candidates')
    d=docs[0]
    if not d.get('exact_address_type') or norm(row['query_address']) not in {norm(a) for a in d.get('addresses',[]) if a}:
        return reject('address_mismatch','not_unique_exact_detailed_address')
    if not provider or not checked_at:return reject('provider_error','missing_provenance')
    try:lat,lon=float(d['latitude']),float(d['longitude'])
    except (ValueError,TypeError,KeyError):return reject('invalid_coordinate','invalid_number')
    # Broad geographic sanity bounds, not proof of facility location or Korean territory.
    if not (math.isfinite(lat) and math.isfinite(lon) and 32<=lat<=39.5 and 124<=lon<=132):
        return reject('invalid_coordinate','outside_sanity_bounds')
    result.update(status='address_candidate',latitude=lat,longitude=lon,matched_address=row['query_address'],precision='address_candidate',reason='facility_location_not_verified')
    return result
