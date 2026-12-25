"""Multi-State Veterans' Homes Configuration & Live Public Research Service.

Supports all 50 U.S. states:
  - Instant curated packs for flagship states (IL, TX, CA, FL, OH, WI, MI, IN, PA, NY)
  - Live public web research via Gemini + Google Search grounding for ANY U.S. state
    (or on-demand refresh of any state), fetching real State Veterans' Homes,
    addresses, phone numbers, eligibility rules, fee policies, and public .gov links.
"""

from __future__ import annotations

import json
import os
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import DEMO_ROOT

STATE_COOKIE_NAME = "vc_state"
DEFAULT_STATE_CODE = "IL"

US_STATES: list[dict[str, str]] = [
    {"code": "AL", "name": "Alabama", "agency": "Alabama Department of Veterans Affairs", "abbr": "ADVA", "url": "https://va.alabama.gov"},
    {"code": "AK", "name": "Alaska", "agency": "Alaska Office of Veterans Affairs", "abbr": "AKOVA", "url": "https://veterans.alaska.gov"},
    {"code": "AZ", "name": "Arizona", "agency": "Arizona Department of Veterans' Services", "abbr": "ADVS", "url": "https://dvs.az.gov"},
    {"code": "AR", "name": "Arkansas", "agency": "Arkansas Department of Veterans Affairs", "abbr": "ADVA", "url": "https://veterans.arkansas.gov"},
    {"code": "CA", "name": "California", "agency": "California Department of Veterans Affairs", "abbr": "CalVet", "url": "https://www.calvet.ca.gov/VetHomes"},
    {"code": "CO", "name": "Colorado", "agency": "Colorado Division of Veterans Community Living Centers", "abbr": "CDHS", "url": "https://cdhs.colorado.gov/benefits-assistance/veterans-community-living-centers"},
    {"code": "CT", "name": "Connecticut", "agency": "Connecticut Department of Veterans Affairs", "abbr": "CTDVA", "url": "https://portal.ct.gov/DVA"},
    {"code": "DE", "name": "Delaware", "agency": "Delaware Commission of Veterans Affairs", "abbr": "DCVA", "url": "https://vets.delaware.gov"},
    {"code": "FL", "name": "Florida", "agency": "Florida Department of Veterans' Affairs", "abbr": "FDVA", "url": "https://www.floridavets.org/locations/state-veterans-nursing-homes/"},
    {"code": "GA", "name": "Georgia", "agency": "Georgia Department of Veterans Service", "abbr": "GDVS", "url": "https://veterans.georgia.gov"},
    {"code": "HI", "name": "Hawaii", "agency": "Hawaii Office of Veterans' Services", "abbr": "OVS", "url": "https://dod.hawaii.gov/ovs/"},
    {"code": "ID", "name": "Idaho", "agency": "Idaho Division of Veterans Services", "abbr": "IDVS", "url": "https://veterans.idaho.gov"},
    {"code": "IL", "name": "Illinois", "agency": "Illinois Department of Veterans' Affairs", "abbr": "IDVA", "url": "https://veterans.illinois.gov/services-benefits/homes.html"},
    {"code": "IN", "name": "Indiana", "agency": "Indiana Department of Veterans Affairs", "abbr": "IDVA", "url": "https://www.in.gov/dva/indiana-veterans-home/"},
    {"code": "IA", "name": "Iowa", "agency": "Iowa Veterans Home", "abbr": "IVH", "url": "https://ivh.iowa.gov"},
    {"code": "KS", "name": "Kansas", "agency": "Kansas Commission on Veterans Affairs Office", "abbr": "KCVAO", "url": "https://kcva.ks.gov"},
    {"code": "KY", "name": "Kentucky", "agency": "Kentucky Department of Veterans Affairs", "abbr": "KDVA", "url": "https://veterans.ky.gov"},
    {"code": "LA", "name": "Louisiana", "agency": "Louisiana Department of Veterans Affairs", "abbr": "LDVA", "url": "https://www.vetaffairs.la.gov"},
    {"code": "ME", "name": "Maine", "agency": "Maine Veterans' Homes", "abbr": "MVH", "url": "https://mainevets.org"},
    {"code": "MD", "name": "Maryland", "agency": "Maryland Department of Veterans and Military Families", "abbr": "DVMF", "url": "https://veterans.maryland.gov"},
    {"code": "MA", "name": "Massachusetts", "agency": "Massachusetts Executive Office of Veterans Services", "abbr": "EOVS", "url": "https://www.mass.gov/orgs/executive-office-of-veterans-services"},
    {"code": "MI", "name": "Michigan", "agency": "Michigan Veteran Homes", "abbr": "MVH", "url": "https://www.michigan.gov/mvh"},
    {"code": "MN", "name": "Minnesota", "agency": "Minnesota Department of Veterans Affairs", "abbr": "MDVA", "url": "https://mn.gov/mdva/homes/"},
    {"code": "MS", "name": "Mississippi", "agency": "Mississippi Veterans Affairs", "abbr": "MSVA", "url": "https://www.msva.ms.gov"},
    {"code": "MO", "name": "Missouri", "agency": "Missouri Veterans Commission", "abbr": "MVC", "url": "https://mvc.dps.mo.gov/homes/"},
    {"code": "MT", "name": "Montana", "agency": "Montana Veterans' Homes", "abbr": "DPHHS", "url": "https://dphhs.mt.gov/sltc/veteranshomes"},
    {"code": "NE", "name": "Nebraska", "agency": "Nebraska Department of Veterans' Affairs", "abbr": "NDVA", "url": "https://veterans.nebraska.gov/homes"},
    {"code": "NV", "name": "Nevada", "agency": "Nevada Department of Veterans Services", "abbr": "NDVS", "url": "https://veterans.nv.gov"},
    {"code": "NH", "name": "New Hampshire", "agency": "New Hampshire Veterans Home", "abbr": "NHVH", "url": "https://www.nh.gov/veterans/"},
    {"code": "NJ", "name": "New Jersey", "agency": "New Jersey Department of Military and Veterans Affairs", "abbr": "NJDMAVA", "url": "https://www.nj.gov/military/veterans/"},
    {"code": "NM", "name": "New Mexico", "agency": "New Mexico State Veterans' Home", "abbr": "NMSVH", "url": "https://www.nmhealth.org/about/ofm/ltcf/nmsvh/"},
    {"code": "NY", "name": "New York", "agency": "New York State Veterans' Homes", "abbr": "NYSDOH", "url": "https://www.health.ny.gov/facilities/veterans/"},
    {"code": "NC", "name": "North Carolina", "agency": "North Carolina Department of Military and Veterans Affairs", "abbr": "NCDMVA", "url": "https://www.milvets.nc.gov"},
    {"code": "ND", "name": "North Dakota", "agency": "North Dakota Veterans Home", "abbr": "NDVH", "url": "https://www.nd.gov/veteranshome/"},
    {"code": "OH", "name": "Ohio", "agency": "Ohio Department of Veterans Services", "abbr": "ODVS", "url": "https://dvs.ohio.gov/veterans-homes"},
    {"code": "OK", "name": "Oklahoma", "agency": "Oklahoma Department of Veterans Affairs", "abbr": "ODVA", "url": "https://oklahoma.gov/veterans.html"},
    {"code": "OR", "name": "Oregon", "agency": "Oregon Department of Veterans' Affairs", "abbr": "ODVA", "url": "https://www.oregon.gov/odva/services/pages/veterans-homes.aspx"},
    {"code": "PA", "name": "Pennsylvania", "agency": "Pennsylvania Department of Military and Veterans Affairs", "abbr": "PA DMVA", "url": "https://www.pa.gov/agencies/dmva/pennsylvania-veterans/veterans-homes.html"},
    {"code": "RI", "name": "Rhode Island", "agency": "Rhode Island Office of Veterans Services", "abbr": "RIVETS", "url": "https://vets.ri.gov"},
    {"code": "SC", "name": "South Carolina", "agency": "South Carolina Department of Veterans' Affairs", "abbr": "SCDVA", "url": "https://scdva.sc.gov"},
    {"code": "SD", "name": "South Dakota", "agency": "South Dakota Department of Veterans Affairs", "abbr": "SDDVA", "url": "https://vetaffairs.sd.gov"},
    {"code": "TN", "name": "Tennessee", "agency": "Tennessee State Veterans' Homes", "abbr": "TSVH", "url": "https://www.tsvh.org"},
    {"code": "TX", "name": "Texas", "agency": "Texas Veterans Land Board", "abbr": "TX VLB", "url": "https://vlb.texas.gov/veterans-homes/"},
    {"code": "UT", "name": "Utah", "agency": "Utah Department of Veterans and Military Affairs", "abbr": "UDVMA", "url": "https://veterans.utah.gov"},
    {"code": "VT", "name": "Vermont", "agency": "Vermont Veterans' Home", "abbr": "VVH", "url": "https://vvh.vermont.gov"},
    {"code": "VA", "name": "Virginia", "agency": "Virginia Department of Veterans Services", "abbr": "DVS", "url": "https://www.dvs.virginia.gov/veterans-care-centers"},
    {"code": "WA", "name": "Washington", "agency": "Washington State Department of Veterans Affairs", "abbr": "WDVA", "url": "https://www.dva.wa.gov/veterans-homes"},
    {"code": "WV", "name": "West Virginia", "agency": "West Virginia Department of Veterans Assistance", "abbr": "WVDVA", "url": "https://veterans.wv.gov"},
    {"code": "WI", "name": "Wisconsin", "agency": "Wisconsin Department of Veterans Affairs", "abbr": "WDVA", "url": "https://dva.wi.gov/Pages/veteransHomes/VeteransHomes.aspx"},
    {"code": "WY", "name": "Wyoming", "agency": "Veterans' Home of Wyoming", "abbr": "VHW", "url": "https://health.wyo.gov/aging/vhow/"},
]

STATE_BY_CODE: dict[str, dict[str, str]] = {s["code"]: s for s in US_STATES}


def _make_home(
    hid: str,
    short_name: str,
    full_name: str,
    city: str,
    county: str,
    address: str,
    phone: str,
    capacity: int,
    occupied: int,
    care_levels: list[str],
    accepts_spouses: bool = True,
    accepts_gold_star: bool = True,
    waitlisted: int = 8,
) -> dict[str, Any]:
    beds_open = max(capacity - occupied, 0)
    occ_pct = round((occupied / capacity) * 100, 1) if capacity else 0.0
    return {
        "id": hid,
        "short_name": short_name,
        "full_name": full_name,
        "city": city,
        "county": county,
        "region": county,
        "street_address": address,
        "admissions_phone": phone,
        "capacity": capacity,
        "occupied": occupied,
        "beds_open": beds_open,
        "occupancy_pct": occ_pct,
        "staffing_pct": 96.4,
        "emar_pct": 99.1,
        "survey_status": "Survey Ready",
        "care_levels": care_levels,
        "accepts_spouses": accepts_spouses,
        "accepts_gold_star": accepts_gold_star,
        "waitlisted": waitlisted,
        "official_capacity_summary": f"{capacity} Beds • " + " & ".join(care_levels),
    }


CURATED_STATE_PACKS: dict[str, dict[str, Any]] = {
    "IL": {
        "state_code": "IL",
        "state_name": "Illinois",
        "agency_name": "Illinois Department of Veterans' Affairs",
        "agency_abbr": "IDVA",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Illinois Veterans' Homes",
        "official_url": "https://veterans.illinois.gov/services-benefits/homes.html",
        "hq_phone": "(217) 782-6641",
        "benefits_phone": "1-800-437-9824",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Honorably discharged U.S. veterans with active duty service who meet Illinois residency guidelines "
            "are eligible for all 5 Illinois Veterans' Homes. Qualifying spouses and surviving spouses may apply "
            "at Quincy and Anna, and Gold Star families are welcome at all 5 homes."
        ),
        "fee_summary": (
            "Inability to pay never prevents admission. Monthly fees are based on monthly income (assets excluded) "
            "and capped at the current annual IDVA per-capita cost of care. Veterans rated 70%–100% service-connected "
            "by the VA pay $0/month."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Recent Physician History & Physical and 90-Day Medical Notes",
            "Immunization Records (TB/Mantoux, Flu, Pneumonia, COVID-19)",
            "Medicare Part A & B and VA Disability Award Letter (if applicable)",
            "Healthcare & Financial Power of Attorney / Advance Directives",
        ],
        "policy_highlights": [
            "Apply to one or multiple homes in a single application",
            "Spouses & surviving spouses welcomed at Quincy and Anna",
            "Memory Care available at Quincy, Manteno, LaSalle, and Chicago",
            "Independent Living (Domiciliary) available at Quincy and Anna",
        ],
        "sources": [
            {"title": "Illinois Veterans' Homes Directory", "url": "https://veterans.illinois.gov/services-benefits/homes.html"},
            {"title": "IDVA Admissions & Benefits", "url": "https://veterans.illinois.gov/services-benefits.html"},
        ],
        "homes": [],  # Uses native Illinois fixtures in valorcare_service.py
    },
    "TX": {
        "state_code": "TX",
        "state_name": "Texas",
        "agency_name": "Texas Veterans Land Board",
        "agency_abbr": "TX VLB",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Texas State Veterans Homes",
        "official_url": "https://vlb.texas.gov/veterans-homes/",
        "hq_phone": "1-800-252-8387",
        "benefits_phone": "1-800-252-VETS (8387)",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Veterans who served honorably in the U.S. Armed Forces, their spouses, and Gold Star parents "
            "are eligible for Texas State Veterans Homes. Residents must meet clinical need for skilled nursing "
            "or memory care; Texas residency is not strictly required for veterans with Texas ties."
        ),
        "fee_summary": (
            "Affordable daily rates are subsidized by the VA per-diem grant. Veterans with a 70%–100% VA "
            "service-connected disability rating pay $0/month for skilled nursing care. Medicare, Medicaid, "
            "long-term care insurance, and private pay are also accepted."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Physician History & Physical and Recent Clinical Progress Notes",
            "Medicare, Medicaid, and Insurance Cards",
            "VA Disability Rating / Award Letter (if applicable)",
            "Medical Power of Attorney & Advance Directives",
        ],
        "policy_highlights": [
            "10 Texas State Veterans Homes serving veterans, spouses & Gold Star parents statewide",
            "Specialized Alzheimer's & Memory Care wings at every facility",
            "70%+ VA service-connected veterans receive skilled nursing care at $0/month",
            "Apply to one or multiple Texas locations with a single intake",
        ],
        "sources": [
            {"title": "Texas State Veterans Homes (TX VLB)", "url": "https://vlb.texas.gov/veterans-homes/"},
            {"title": "TX VLB Admissions & Eligibility", "url": "https://vlb.texas.gov/veterans-homes/admissions/"},
        ],
        "homes": [
            _make_home("tx_floresville", "Floresville Home", "Frank M. Tejeda Texas State Veterans Home", "Floresville", "Wilson County", "200 Veterans Dr., Floresville, TX 78114", "(830) 216-9456", 160, 148, ["Skilled Nursing", "Memory Care"], True, True, 9),
            _make_home("tx_temple", "Temple Home", "William R. Courtney Texas State Veterans Home", "Temple", "Bell County", "1424 Martin Luther King Jr. Ln., Temple, TX 76504", "(254) 791-8280", 160, 151, ["Skilled Nursing", "Memory Care"], True, True, 12),
            _make_home("tx_elpaso", "El Paso Home", "Ambrosio Guillen Texas State Veterans Home", "El Paso", "El Paso County", "9650 Kenworthy St., El Paso, TX 79924", "(915) 751-0767", 160, 144, ["Skilled Nursing", "Memory Care"], True, True, 7),
            _make_home("tx_bonham", "Bonham Home", "Clyde W. Cosper Texas State Veterans Home", "Bonham", "Fannin County", "1300 Seven Oaks Rd., Bonham, TX 75418", "(903) 640-8387", 160, 146, ["Skilled Nursing", "Memory Care"], True, True, 6),
            _make_home("tx_mcallen", "McAllen Home", "Alfredo Gonzalez Texas State Veterans Home", "McAllen", "Hidalgo County", "301 E. Yuma Ave., McAllen, TX 78503", "(956) 682-4224", 160, 152, ["Skilled Nursing", "Memory Care"], True, True, 11),
            _make_home("tx_amarillo", "Amarillo Home", "Ussery-Roan Texas State Veterans Home", "Amarillo", "Potter County", "1020 Tascosa Rd., Amarillo, TX 79124", "(806) 322-8387", 120, 108, ["Skilled Nursing", "Memory Care"], True, True, 5),
        ],
    },
    "CA": {
        "state_code": "CA",
        "state_name": "California",
        "agency_name": "California Department of Veterans Affairs",
        "agency_abbr": "CalVet",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Veterans Homes of California",
        "official_url": "https://www.calvet.ca.gov/VetHomes",
        "hq_phone": "1-800-952-5626",
        "benefits_phone": "1-800-952-5626",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Aged (55+) or disabled veterans who served honorably on active duty and are California residents "
            "are eligible for the Veterans Homes of California. Qualifying spouses and domestic partners may "
            "also apply alongside eligible veterans."
        ),
        "fee_summary": (
            "Monthly member fees are based strictly on a percentage of monthly income (assets are never taken) "
            "and capped by level of care. Veterans rated 70%–100% service-connected by the VA pay $0/month "
            "for Skilled Nursing and Memory Care."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "CalVet Medical History & Physical Examination",
            "Proof of California Residency & Photo ID",
            "Medicare, Medi-Cal, and VA Award Letter (if applicable)",
            "Healthcare Power of Attorney & Advance Directives",
        ],
        "policy_highlights": [
            "8 Veterans Homes of California offering Independent Living, Assisted Living, Skilled Nursing & Memory Care",
            "Yountville is the largest veterans' home in the United States",
            "Income-based monthly fees with $0/month skilled nursing for 70%+ VA service-connected veterans",
            "Full on-campus rehabilitation, dining, recreation, and VA care coordination",
        ],
        "sources": [
            {"title": "Veterans Homes of California (CalVet)", "url": "https://www.calvet.ca.gov/VetHomes"},
            {"title": "CalVet Admissions & Eligibility", "url": "https://www.calvet.ca.gov/VetHomes/Pages/Eligibility.aspx"},
        ],
        "homes": [
            _make_home("ca_yountville", "Yountville Home", "Veterans Home of California — Yountville", "Yountville", "Napa County", "260 California Dr., Yountville, CA 94599", "(707) 944-4600", 480, 442, ["Skilled Nursing", "Memory Care", "Independent Living"], True, False, 18),
            _make_home("ca_chulavista", "Chula Vista Home", "Veterans Home of California — Chula Vista", "Chula Vista", "San Diego County", "700 E. Naples Ct., Chula Vista, CA 91911", "(619) 482-6010", 300, 278, ["Skilled Nursing", "Memory Care", "Independent Living"], True, False, 14),
            _make_home("ca_westla", "West Los Angeles Home", "Veterans Home of California — West Los Angeles", "Los Angeles", "Los Angeles County", "11500 Nimitz Ave., Los Angeles, CA 90049", "(424) 832-8200", 396, 362, ["Skilled Nursing", "Memory Care", "Independent Living"], True, False, 21),
            _make_home("ca_fresno", "Fresno Home", "Veterans Home of California — Fresno", "Fresno", "Fresno County", "2811 W. California Ave., Fresno, CA 93706", "(559) 493-4400", 300, 274, ["Skilled Nursing", "Memory Care"], True, False, 10),
            _make_home("ca_redding", "Redding Home", "Veterans Home of California — Redding", "Redding", "Shasta County", "3400 Knighton Rd., Redding, CA 96002", "(530) 224-3300", 150, 138, ["Skilled Nursing", "Memory Care"], True, False, 8),
        ],
    },
    "FL": {
        "state_code": "FL",
        "state_name": "Florida",
        "agency_name": "Florida Department of Veterans' Affairs",
        "agency_abbr": "FDVA",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Florida State Veterans' Homes",
        "official_url": "https://www.floridavets.org/locations/state-veterans-nursing-homes/",
        "hq_phone": "(727) 518-3202",
        "benefits_phone": "1-844-693-5838",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Honorably discharged veterans who have been Florida residents for at least 1 year prior to admission "
            "and require skilled nursing, memory care, or domiciliary assisted living are eligible for Florida "
            "State Veterans' Homes."
        ),
        "fee_summary": (
            "Fees are based on ability to pay and never exceed the actual cost of care. Veterans with a 70%–100% "
            "VA service-connected disability rating pay $0/month for nursing home care."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Proof of Florida Residency (1+ year)",
            "Physician Medical Certification & Recent Clinical Notes",
            "Medicare, Medicaid, and VA Disability Award Letter",
            "Healthcare Surrogate / Power of Attorney & Living Will",
        ],
        "policy_highlights": [
            "9 Florida State Veterans' Homes across the state (8 Skilled Nursing + 1 Domiciliary)",
            "Dedicated Alzheimer's & Dementia Memory Care units",
            "Veterans with 70%+ VA service-connected rating pay $0/month",
            "24/7 licensed nursing, rehabilitation therapy, and VA care coordination",
        ],
        "sources": [
            {"title": "Florida State Veterans' Nursing Homes (FDVA)", "url": "https://www.floridavets.org/locations/state-veterans-nursing-homes/"},
        ],
        "homes": [
            _make_home("fl_daytona", "Daytona Beach Home", "Emory L. Bennett State Veterans' Nursing Home", "Daytona Beach", "Volusia County", "1920 Mason Ave., Daytona Beach, FL 32117", "(386) 274-3460", 120, 112, ["Skilled Nursing", "Memory Care"], False, False, 10),
            _make_home("fl_landolakes", "Land O' Lakes Home", "Baldomero Lopez State Veterans' Nursing Home", "Land O' Lakes", "Pasco County", "6919 Parkway Blvd., Land O' Lakes, FL 34639", "(813) 558-5000", 120, 114, ["Skilled Nursing", "Memory Care"], False, False, 14),
            _make_home("fl_pembroke", "Pembroke Pines Home", "Alexander 'Sandy' Nininger State Veterans' Nursing Home", "Pembroke Pines", "Broward County", "8401 W. Cypress Dr., Pembroke Pines, FL 33025", "(954) 985-4824", 120, 110, ["Skilled Nursing", "Memory Care"], False, False, 12),
            _make_home("fl_staugustine", "St. Augustine Home", "Clyde E. Lassen State Veterans' Nursing Home", "St. Augustine", "St. Johns County", "4650 State Rd. 16, St. Augustine, FL 32092", "(904) 940-2193", 120, 115, ["Skilled Nursing", "Memory Care"], False, False, 11),
            _make_home("fl_lakecity", "Lake City Domiciliary", "Robert H. Jenkins Jr. Veterans' Domiciliary Home", "Lake City", "Columbia County", "751 SE Sycamore Terrace, Lake City, FL 32025", "(386) 758-0600", 149, 134, ["Independent Living"], False, False, 6),
        ],
    },
    "OH": {
        "state_code": "OH",
        "state_name": "Ohio",
        "agency_name": "Ohio Department of Veterans Services",
        "agency_abbr": "ODVS",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Ohio Veterans Homes",
        "official_url": "https://dvs.ohio.gov/veterans-homes",
        "hq_phone": "(614) 644-0898",
        "benefits_phone": "1-877-644-6838",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Wartime veterans who served honorably and have been Ohio residents for at least 1 year are eligible "
            "for Ohio Veterans Homes in Sandusky and Georgetown."
        ),
        "fee_summary": (
            "Monthly assessments are based on ability to pay (income-based) and veterans with a 70%–100% VA "
            "service-connected disability rating pay $0/month for skilled nursing care."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Proof of Ohio Residency (1+ year)",
            "Physician History & Physical & 90-Day Medical Records",
            "Medicare & VA Disability Rating Letter",
            "Healthcare & Financial Power of Attorney",
        ],
        "policy_highlights": [
            "2 Ohio Veterans Homes: Sandusky (Skilled Nursing, Memory Care & Domiciliary) and Georgetown (Skilled Nursing & Memory Care)",
            "Veterans with 70%+ VA service-connected rating pay $0/month",
            "Full on-site therapy, activities, dining, and VA medical transportation",
        ],
        "sources": [
            {"title": "Ohio Veterans Homes (ODVS)", "url": "https://dvs.ohio.gov/veterans-homes"},
        ],
        "homes": [
            _make_home("oh_sandusky", "Sandusky Home", "Ohio Veterans Home — Sandusky", "Sandusky", "Erie County", "3416 Columbus Ave., Sandusky, OH 44870", "(419) 625-2454", 427, 392, ["Skilled Nursing", "Memory Care", "Independent Living"], False, False, 15),
            _make_home("oh_georgetown", "Georgetown Home", "Ohio Veterans Home — Georgetown", "Georgetown", "Brown County", "2003 Veterans Blvd., Georgetown, OH 45121", "(937) 378-2900", 168, 154, ["Skilled Nursing", "Memory Care"], False, False, 9),
        ],
    },
    "WI": {
        "state_code": "WI",
        "state_name": "Wisconsin",
        "agency_name": "Wisconsin Department of Veterans Affairs",
        "agency_abbr": "WDVA",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Wisconsin Veterans Homes",
        "official_url": "https://dva.wi.gov/Pages/veteransHomes/VeteransHomes.aspx",
        "hq_phone": "1-800-947-8387",
        "benefits_phone": "1-800-WIS-VETS",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Honorably discharged Wisconsin veterans, qualifying spouses, surviving spouses, and Gold Star parents "
            "are eligible for Wisconsin Veterans Homes at King, Union Grove, and Chippewa Falls."
        ),
        "fee_summary": (
            "Veterans with a 70%–100% VA service-connected disability rating pay $0/month for skilled nursing care. "
            "Medicaid, Medicare, private pay, and VA Aid & Attendance are coordinated by each home's Admissions Office."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Physician History & Physical & Medication List",
            "Medicare, Medicaid & VA Rating Letter",
            "Healthcare & Financial Power of Attorney",
        ],
        "policy_highlights": [
            "3 Wisconsin Veterans Homes: King, Union Grove, and Chippewa Falls",
            "Welcomes Veterans, Spouses, Surviving Spouses, and Gold Star Parents",
            "70%+ VA service-connected veterans pay $0/month for skilled nursing",
        ],
        "sources": [
            {"title": "Wisconsin Veterans Homes (WDVA)", "url": "https://dva.wi.gov/Pages/veteransHomes/VeteransHomes.aspx"},
        ],
        "homes": [
            _make_home("wi_king", "King Home", "Wisconsin Veterans Home at King", "King", "Waupaca County", "N2665 County Rd. QQ, King, WI 54946", "(715) 258-5586", 448, 412, ["Skilled Nursing", "Memory Care"], True, True, 14),
            _make_home("wi_uniongrove", "Union Grove Home", "Wisconsin Veterans Home at Union Grove", "Union Grove", "Racine County", "21425 G Spring St., Union Grove, WI 53182", "(262) 878-6700", 158, 146, ["Skilled Nursing", "Memory Care"], True, True, 10),
            _make_home("wi_chippewa", "Chippewa Falls Home", "Wisconsin Veterans Home at Chippewa Falls", "Chippewa Falls", "Chippewa County", "2175 E. Park Ave., Chippewa Falls, WI 54729", "(715) 720-6775", 72, 68, ["Skilled Nursing", "Memory Care"], True, True, 8),
        ],
    },
    "MI": {
        "state_code": "MI",
        "state_name": "Michigan",
        "agency_name": "Michigan Veteran Homes",
        "agency_abbr": "MVH",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Michigan Veteran Homes",
        "official_url": "https://www.michigan.gov/mvh",
        "hq_phone": "1-800-642-4838",
        "benefits_phone": "1-800-MICH-VET",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Honorably discharged Michigan veterans, spouses, surviving spouses, and Gold Star parents needing "
            "skilled nursing or memory care are eligible for Michigan Veteran Homes."
        ),
        "fee_summary": (
            "Monthly charges are based on ability to pay; veterans with a 70%–100% VA service-connected disability "
            "rating receive skilled nursing care at $0/month."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Physician History & Physical & Recent Clinical Notes",
            "Medicare, Medicaid & VA Rating Letter",
            "Power of Attorney & Advance Directives",
        ],
        "policy_highlights": [
            "3 Michigan Veteran Homes: Grand Rapids, Chesterfield Township, and Marquette (D.J. Jacobetti)",
            "Modern neighborhood-style small-home design with private rooms",
            "Welcomes Veterans, Spouses, Surviving Spouses, and Gold Star Parents",
        ],
        "sources": [
            {"title": "Michigan Veteran Homes", "url": "https://www.michigan.gov/mvh"},
        ],
        "homes": [
            _make_home("mi_grandrapids", "Grand Rapids Home", "Michigan Veteran Homes at Grand Rapids", "Grand Rapids", "Kent County", "2950 Monroe Ave. NE, Grand Rapids, MI 49505", "(616) 364-5300", 128, 118, ["Skilled Nursing", "Memory Care"], True, True, 11),
            _make_home("mi_chesterfield", "Chesterfield Twp Home", "Michigan Veteran Homes at Chesterfield Township", "Chesterfield Twp", "Macomb County", "47901 Sugarbush Rd., Chesterfield Twp, MI 48047", "(586) 210-7100", 128, 121, ["Skilled Nursing", "Memory Care"], True, True, 13),
            _make_home("mi_marquette", "Marquette Home", "Michigan Veteran Homes D.J. Jacobetti", "Marquette", "Marquette County", "425 Fisher St., Marquette, MI 49855", "(906) 226-3576", 156, 142, ["Skilled Nursing", "Memory Care"], True, True, 7),
        ],
    },
    "IN": {
        "state_code": "IN",
        "state_name": "Indiana",
        "agency_name": "Indiana Department of Veterans Affairs",
        "agency_abbr": "IDVA (IN)",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Indiana Veterans' Home",
        "official_url": "https://www.in.gov/dva/indiana-veterans-home/",
        "hq_phone": "(765) 463-1502",
        "benefits_phone": "(800) 400-4520",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Honorably discharged Indiana veterans, spouses, and surviving spouses who have resided in Indiana "
            "for at least 1 year are eligible for Skilled Nursing, Memory Care, or Independent Living at the "
            "Indiana Veterans' Home in West Lafayette."
        ),
        "fee_summary": (
            "Fees are based on ability to pay; veterans with a 70%–100% VA service-connected disability rating "
            "pay $0/month for skilled nursing care."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Physician History & Physical & Immunization Records",
            "Medicare, Medicaid & VA Rating Letter",
            "Healthcare & Financial Power of Attorney",
        ],
        "policy_highlights": [
            "Scenic 240-acre campus in West Lafayette serving all of Indiana",
            "Offers Skilled Nursing, Memory Care, Short-Term Rehab & Independent Living",
            "Welcomes Veterans, Spouses, and Surviving Spouses",
        ],
        "sources": [
            {"title": "Indiana Veterans' Home", "url": "https://www.in.gov/dva/indiana-veterans-home/"},
        ],
        "homes": [
            _make_home("in_westlafayette", "West Lafayette Home", "Indiana Veterans' Home — West Lafayette", "West Lafayette", "Tippecanoe County", "3851 N. River Rd., West Lafayette, IN 47906", "(765) 463-1502", 252, 228, ["Skilled Nursing", "Memory Care", "Independent Living"], True, False, 12),
        ],
    },
    "PA": {
        "state_code": "PA",
        "state_name": "Pennsylvania",
        "agency_name": "Pennsylvania Department of Military and Veterans Affairs",
        "agency_abbr": "PA DMVA",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "Pennsylvania Veterans' Homes",
        "official_url": "https://www.pa.gov/agencies/dmva/pennsylvania-veterans/veterans-homes.html",
        "hq_phone": "1-800-547-2838",
        "benefits_phone": "1-800-547-2838",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Honorably discharged Pennsylvania veterans and their spouses are eligible for Pennsylvania's "
            "6 State Veterans' Homes offering Skilled Nursing, Memory Care, and Personal Care."
        ),
        "fee_summary": (
            "Monthly maintenance fees are based on ability to pay; veterans rated 70%–100% VA service-connected "
            "receive skilled nursing care at $0/month."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Physician Medical Evaluation & Recent Clinical Notes",
            "Medicare, Medicaid & VA Rating Letter",
            "Power of Attorney & Advance Directives",
        ],
        "policy_highlights": [
            "6 Veterans' Homes across Pennsylvania (Erie, Hollidaysburg, Spring City, Pittsburgh, Scranton, Philadelphia)",
            "Serves both Veterans and qualifying Spouses",
            "Skilled Nursing, Memory Care, and Personal Care levels available",
        ],
        "sources": [
            {"title": "Pennsylvania Veterans' Homes (DMVA)", "url": "https://www.pa.gov/agencies/dmva/pennsylvania-veterans/veterans-homes.html"},
        ],
        "homes": [
            _make_home("pa_hollidaysburg", "Hollidaysburg Home", "Hollidaysburg Veterans' Home", "Duncansville", "Blair County", "138 Veterans Blvd., Duncansville, PA 16635", "(814) 696-5201", 320, 294, ["Skilled Nursing", "Memory Care", "Independent Living"], True, False, 11),
            _make_home("pa_springcity", "Southeastern Home", "Southeastern Veterans' Center", "Spring City", "Chester County", "1 Veterans Dr., Spring City, PA 19475", "(610) 948-2400", 238, 222, ["Skilled Nursing", "Memory Care"], True, False, 14),
            _make_home("pa_pittsburgh", "Southwestern Home", "Southwestern Veterans' Center", "Pittsburgh", "Allegheny County", "7060 Highland Dr., Pittsburgh, PA 15206", "(412) 665-6706", 236, 218, ["Skilled Nursing", "Memory Care"], True, False, 10),
            _make_home("pa_scranton", "Gino Merli Center", "Gino J. Merli Veterans' Center", "Scranton", "Lackawanna County", "401 Penn Ave., Scranton, PA 18503", "(570) 961-4300", 196, 181, ["Skilled Nursing", "Memory Care"], True, False, 8),
        ],
    },
    "NY": {
        "state_code": "NY",
        "state_name": "New York",
        "agency_name": "New York State Veterans' Homes",
        "agency_abbr": "NYSDOH",
        "portal_title": "VA Unified Care Portal",
        "homes_plural": "New York State Veterans' Homes",
        "official_url": "https://www.health.ny.gov/facilities/veterans/",
        "hq_phone": "(800) 635-6534",
        "benefits_phone": "1-888-838-7697",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "curated_verified",
        "eligibility_summary": (
            "Honorably discharged New York State veterans, spouses, unremarried surviving spouses, and Gold Star "
            "parents needing skilled nursing or memory care are eligible for New York State Veterans' Homes."
        ),
        "fee_summary": (
            "Veterans with a 70%–100% VA service-connected disability rating pay $0/month for skilled nursing care. "
            "Medicare, Medicaid, and private insurance are accepted."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Physician Medical Assessment (PRI / Screen) & 90-Day Notes",
            "Medicare, Medicaid & VA Rating Letter",
            "Health Care Proxy & Advance Directives",
        ],
        "policy_highlights": [
            "5 New York State Veterans' Homes: Oxford, St. Albans, Batavia, Montrose, and Stony Brook",
            "Welcomes Veterans, Spouses, Surviving Spouses, and Gold Star Parents",
            "Skilled Nursing, Short-Term Rehabilitation, and Memory Care",
        ],
        "sources": [
            {"title": "New York State Veterans' Homes", "url": "https://www.health.ny.gov/facilities/veterans/"},
        ],
        "homes": [
            _make_home("ny_oxford", "Oxford Home", "New York State Veterans' Home at Oxford", "Oxford", "Chenango County", "4207 State Hwy. 220, Oxford, NY 13830", "(607) 843-3100", 242, 224, ["Skilled Nursing", "Memory Care"], True, True, 9),
            _make_home("ny_stalbans", "St. Albans Home", "New York State Veterans' Home at St. Albans", "Jamaica", "Queens County", "178-50 Linden Blvd., Jamaica, NY 11434", "(718) 990-0300", 250, 236, ["Skilled Nursing", "Memory Care"], True, True, 16),
            _make_home("ny_montrose", "Montrose Home", "New York State Veterans' Home at Montrose", "Montrose", "Westchester County", "2090 Albany Post Rd., Montrose, NY 10548", "(914) 788-6000", 252, 234, ["Skilled Nursing", "Memory Care"], True, True, 12),
            _make_home("ny_batavia", "Batavia Home", "New York State Veterans' Home at Batavia", "Batavia", "Genesee County", "220 Richmond Ave., Batavia, NY 14020", "(585) 345-2000", 126, 117, ["Skilled Nursing", "Memory Care"], True, True, 7),
            _make_home("ny_stonybrook", "Stony Brook Home", "Long Island State Veterans Home at Stony Brook", "Stony Brook", "Suffolk County", "100 Patriots Rd., Stony Brook, NY 11790", "(631) 444-8500", 350, 326, ["Skilled Nursing", "Memory Care"], True, True, 19),
        ],
    },
}


STATE_THEMES: dict[str, dict[str, str]] = {
    "IL": {
        "primary": "#005180",
        "primary_dark": "#003E62",
        "accent": "#C3371E",
        "gold": "#d4af37",
        "surface_tint": "#eef3f9",
        "tagline": "Serving Those Who Served Illinois",
        "emblem_motif": "star",
    },
    "TX": {
        "primary": "#002868",
        "primary_dark": "#001b47",
        "accent": "#BF0A30",
        "gold": "#d4af37",
        "surface_tint": "#eef2f8",
        "tagline": "Serving Texas Veterans Since 1946",
        "emblem_motif": "lone_star",
    },
    "CA": {
        "primary": "#003262",
        "primary_dark": "#002142",
        "accent": "#B47B00",
        "gold": "#FDB515",
        "surface_tint": "#f4f6fa",
        "tagline": "CalVet — Serving California's Veterans & Families",
        "emblem_motif": "sunburst",
    },
    "FL": {
        "primary": "#003B6F",
        "primary_dark": "#00264a",
        "accent": "#D35400",
        "gold": "#F39C12",
        "surface_tint": "#f0f5fa",
        "tagline": "Honoring Those Who Served Florida & Nation",
        "emblem_motif": "sunburst",
    },
    "OH": {
        "primary": "#002B5C",
        "primary_dark": "#001d3f",
        "accent": "#BB0000",
        "gold": "#D4AF37",
        "surface_tint": "#f1f4f9",
        "tagline": "Serving Ohio's Veterans With Dignity & Honor",
        "emblem_motif": "shield",
    },
    "WI": {
        "primary": "#1B365D",
        "primary_dark": "#112440",
        "accent": "#C5050C",
        "gold": "#D4AF37",
        "surface_tint": "#f2f5f9",
        "tagline": "Forward Together for Wisconsin Veterans",
        "emblem_motif": "shield",
    },
    "MI": {
        "primary": "#00274C",
        "primary_dark": "#001a33",
        "accent": "#006644",
        "gold": "#FFCB05",
        "surface_tint": "#eff5f3",
        "tagline": "Care & Honor for Michigan's Veterans",
        "emblem_motif": "shield",
    },
    "IN": {
        "primary": "#002D62",
        "primary_dark": "#001e42",
        "accent": "#B57B00",
        "gold": "#F2A900",
        "surface_tint": "#f3f5fa",
        "tagline": "Serving Hoosier Veterans & Families",
        "emblem_motif": "torch",
    },
    "PA": {
        "primary": "#002D72",
        "primary_dark": "#001e4d",
        "accent": "#1E6B52",
        "gold": "#FFB81C",
        "surface_tint": "#f1f5f9",
        "tagline": "Keystone Care for Pennsylvania Veterans",
        "emblem_motif": "keystone",
    },
    "NY": {
        "primary": "#002D72",
        "primary_dark": "#001c4a",
        "accent": "#007398",
        "gold": "#F2A900",
        "surface_tint": "#eef5f9",
        "tagline": "Excelsior Care for New York's Veterans",
        "emblem_motif": "shield",
    },
    "VA": {
        "primary": "#002B5C",
        "primary_dark": "#001b3a",
        "accent": "#C8102E",
        "gold": "#D4AF37",
        "surface_tint": "#f2f4f8",
        "tagline": "Serving Virginia's Veterans & Military Families",
        "emblem_motif": "star",
    },
}


def _default_theme_for_state(state_code: str) -> dict[str, str]:
    code = (state_code or DEFAULT_STATE_CODE).upper()
    if code in STATE_THEMES:
        t = dict(STATE_THEMES[code])
    else:
        # Deterministic distinct civic palette for any of the 50 states
        palettes = [
            ("#0f4c81", "#093154", "#c0392b", "#d4af37", "#eef4fa"),
            ("#1b4332", "#102a1f", "#b45309", "#e9c46a", "#eef6f2"),
            ("#1e3a5f", "#12253e", "#9b2226", "#ee9b00", "#eff3f8"),
            ("#283655", "#192236", "#d64933", "#f4a261", "#f0f3f8"),
            ("#004e64", "#003242", "#c8553d", "#f2c14e", "#edf6f8"),
            ("#2c3e50", "#1a252f", "#b8336a", "#e5b80b", "#f1f4f7"),
        ]
        idx = sum(ord(ch) for ch in code) % len(palettes)
        p, pd, acc, gold, tint = palettes[idx]
        meta = STATE_BY_CODE.get(code, STATE_BY_CODE[DEFAULT_STATE_CODE])
        t = {
            "primary": p,
            "primary_dark": pd,
            "accent": acc,
            "gold": gold,
            "surface_tint": tint,
            "tagline": f"Serving {meta['name']}'s Veterans & Families",
            "emblem_motif": "star",
        }
    t["hero_gradient"] = f"linear-gradient(135deg, {t['primary_dark']} 0%, {t['primary']} 58%, {t['accent']} 100%)"
    if code == "IL":
        t.setdefault("logo_url", "/static/img/idva_logo_header.png")
        t.setdefault("seal_url", "/static/img/idva_seal.png")
    else:
        t.setdefault("logo_url", "")
        t.setdefault("seal_url", "")
    return t


def _cache_dir() -> Path:
    d = DEMO_ROOT / "captures" / "state_configs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _active_state_path() -> Path:
    return _cache_dir() / "_active_state.json"


def get_active_state_code() -> str:
    p = _active_state_path()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            code = str(data.get("state_code") or DEFAULT_STATE_CODE).upper()
            if code in STATE_BY_CODE:
                return code
        except Exception:
            pass
    return DEFAULT_STATE_CODE


def set_active_state_code(state_code: str) -> str:
    code = (state_code or DEFAULT_STATE_CODE).strip().upper()
    if code not in STATE_BY_CODE:
        code = DEFAULT_STATE_CODE
    try:
        _active_state_path().write_text(
            json.dumps(
                {
                    "state_code": code,
                    "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    except Exception:
        pass
    return code


def _docs_dir(state_code: str) -> Path:
    d = _cache_dir() / state_code.upper() / "docs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _custom_path(state_code: str) -> Path:
    return _cache_dir() / f"{state_code.upper()}_custom.json"


def _load_custom_overlay(state_code: str) -> dict[str, Any]:
    p = _custom_path(state_code)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "custom_info": {},
        "uploaded_documents": [],
    }


def _save_custom_overlay(state_code: str, data: dict[str, Any]) -> None:
    _custom_path(state_code).write_text(json.dumps(data, indent=2), encoding="utf-8")


def _extract_document_text(filename: str, content_bytes: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".txt", ".md", ".csv", ".json", ".html", ".xml"):
        try:
            return content_bytes.decode("utf-8", errors="replace")[:12000]
        except Exception:
            return ""
    if ext == ".pdf":
        try:
            import pypdfium2 as pdfium  # type: ignore[import-untyped]

            doc = pdfium.PdfDocument(content_bytes)
            chunks: list[str] = []
            for i in range(min(len(doc), 12)):
                page = doc[i]
                tp = page.get_textpage()
                txt = tp.get_text_range()
                if txt:
                    chunks.append(txt.strip())
                tp.close()
                page.close()
            doc.close()
            return "\n\n".join(chunks)[:12000]
        except Exception:
            return ""
    return ""


def _sanitize_hex_color(val: str | None) -> str | None:
    if not val:
        return None
    s = str(val).strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return s.upper()
    return None


def upload_state_document(
    state_code: str,
    filename: str,
    content_bytes: bytes,
    content_type: str = "",
    doc_role: str = "policy",
) -> dict[str, Any]:
    """Store a Super Admin uploaded state document, logo, or seal and extract text for AI enrichment."""
    code = (state_code or DEFAULT_STATE_CODE).strip().upper()
    if code not in STATE_BY_CODE:
        raise ValueError(f"Unsupported state code '{code}'")

    safe_orig = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(filename or "document.txt").name).strip("_") or "document.txt"
    doc_id = f"sdoc_{secrets.token_hex(5)}"
    stored_name = f"{doc_id}_{safe_orig}"
    out_path = _docs_dir(code) / stored_name
    out_path.write_bytes(content_bytes)

    ext = Path(safe_orig).suffix.lower()
    is_image = ext in (".png", ".jpg", ".jpeg", ".svg", ".webp") or content_type.startswith("image/")
    role_norm = (doc_role or "policy").strip().lower()
    if is_image and role_norm == "policy":
        role_norm = "logo"

    extracted = "" if is_image else _extract_document_text(safe_orig, content_bytes)
    preview = re.sub(r"\s+", " ", extracted).strip()[:280] if extracted else (
        f"Uploaded {role_norm} asset ({safe_orig})" if is_image else "Binary document stored"
    )

    asset_url = f"/api/config/state/assets/{code}/{stored_name}"
    record = {
        "id": doc_id,
        "filename": safe_orig,
        "stored_name": stored_name,
        "doc_role": role_norm,
        "content_type": content_type or ("image/png" if is_image else "application/octet-stream"),
        "is_image": is_image,
        "size_bytes": len(content_bytes),
        "url": asset_url,
        "uploaded_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "text_preview": preview,
        "extracted_text": extracted,
    }

    overlay = _load_custom_overlay(code)
    docs = [d for d in (overlay.get("uploaded_documents") or []) if d.get("id") != doc_id]
    docs.append(record)
    overlay["uploaded_documents"] = docs

    # If logo or seal uploaded, wire directly into custom_info theme
    cinfo = dict(overlay.get("custom_info") or {})
    if role_norm == "logo" and is_image:
        cinfo["custom_logo_url"] = asset_url
    elif role_norm == "seal" and is_image:
        cinfo["custom_seal_url"] = asset_url
    overlay["custom_info"] = cinfo
    _save_custom_overlay(code, overlay)
    return record


def delete_state_document(state_code: str, doc_id: str) -> bool:
    code = (state_code or DEFAULT_STATE_CODE).strip().upper()
    overlay = _load_custom_overlay(code)
    docs = list(overlay.get("uploaded_documents") or [])
    target = next((d for d in docs if d.get("id") == doc_id), None)
    if not target:
        return False
    stored = target.get("stored_name")
    if stored:
        fpath = _docs_dir(code) / stored
        if fpath.exists():
            try:
                fpath.unlink()
            except Exception:
                pass
    overlay["uploaded_documents"] = [d for d in docs if d.get("id") != doc_id]
    cinfo = dict(overlay.get("custom_info") or {})
    if cinfo.get("custom_logo_url") == target.get("url"):
        cinfo.pop("custom_logo_url", None)
    if cinfo.get("custom_seal_url") == target.get("url"):
        cinfo.pop("custom_seal_url", None)
    overlay["custom_info"] = cinfo
    _save_custom_overlay(code, overlay)
    return True


def save_state_custom_info(state_code: str, custom_info: dict[str, Any]) -> dict[str, Any]:
    code = (state_code or DEFAULT_STATE_CODE).strip().upper()
    if code not in STATE_BY_CODE:
        raise ValueError(f"Unsupported state code '{code}'")
    overlay = _load_custom_overlay(code)
    cur = dict(overlay.get("custom_info") or {})
    for key in (
        "portal_title",
        "agency_name",
        "agency_abbr",
        "tagline",
        "hq_phone",
        "benefits_phone",
        "official_url",
        "visiting_hours",
        "admin_notes",
        "eligibility_summary",
        "fee_summary",
    ):
        if key in custom_info and custom_info[key] is not None:
            val = str(custom_info[key]).strip()
            if val:
                cur[key] = val
            else:
                cur.pop(key, None)

    for ckey in ("primary", "primary_dark", "accent", "gold", "surface_tint"):
        if ckey in custom_info:
            san = _sanitize_hex_color(custom_info.get(ckey))
            if san:
                cur[f"theme_{ckey}"] = san
            elif custom_info.get(ckey) == "":
                cur.pop(f"theme_{ckey}", None)

    overlay["custom_info"] = cur
    _save_custom_overlay(code, overlay)
    return cur


def get_state_asset_path(state_code: str, stored_name: str) -> Path | None:
    code = (state_code or DEFAULT_STATE_CODE).strip().upper()
    safe_name = Path(stored_name).name
    if safe_name != stored_name or not safe_name:
        return None
    p = _docs_dir(code) / safe_name
    if p.exists() and p.is_file():
        return p
    return None


def _cache_path(state_code: str) -> Path:
    return _cache_dir() / f"{state_code.upper()}.json"


def _build_generic_state_fallback(state_code: str) -> dict[str, Any]:
    meta = STATE_BY_CODE.get(state_code.upper(), STATE_BY_CODE[DEFAULT_STATE_CODE])
    st_name = meta["name"]
    abbr = meta["abbr"]
    slug = state_code.lower()
    return {
        "state_code": state_code.upper(),
        "state_name": st_name,
        "agency_name": meta["agency"],
        "agency_abbr": abbr,
        "portal_title": "VA Unified Care Portal",
        "homes_plural": f"{st_name} State Veterans' Homes",
        "official_url": meta["url"],
        "hq_phone": "1-800-827-1000",
        "benefits_phone": "1-800-827-1000",
        "visiting_hours": "8:00 AM – 8:00 PM daily",
        "source_mode": "baseline_fallback",
        "eligibility_summary": (
            f"Honorably discharged U.S. veterans who meet {st_name} residency and clinical care guidelines "
            f"may apply for admission to {st_name} State Veterans' Homes. Contact {meta['agency']} for "
            "spouse and Gold Star family eligibility details."
        ),
        "fee_summary": (
            "Monthly charges are coordinated based on ability to pay and VA per-diem support. Veterans with a "
            "70%–100% VA service-connected disability rating pay $0/month for skilled nursing care."
        ),
        "required_documents": [
            "Military Discharge Papers (DD-214)",
            "Recent Physician History & Physical and Clinical Notes",
            "Immunization Records (TB, Flu, Pneumonia, COVID-19)",
            "Medicare, Medicaid & VA Disability Award Letter",
            "Healthcare & Financial Power of Attorney / Advance Directives",
        ],
        "policy_highlights": [
            f"Operated by {meta['agency']} ({abbr})",
            "24/7 Skilled Nursing and Memory Care with VA care coordination",
            "Veterans with 70%+ VA service-connected rating pay $0/month",
        ],
        "sources": [{"title": f"{meta['agency']} Official Portal", "url": meta["url"]}],
        "homes": [
            _make_home(
                f"{slug}_central",
                f"{st_name} Veterans' Home",
                f"{st_name} State Veterans' Home — Central Campus",
                st_name,
                f"{st_name} Statewide",
                f"See {meta['url']} for campus locations",
                "1-800-827-1000",
                160,
                144,
                ["Skilled Nursing", "Memory Care"],
                True,
                True,
                8,
            ),
        ],
    }


def _research_state_via_gemini_search(
    state_code: str,
    extra_context: str = "",
) -> dict[str, Any] | None:
    """Use Gemini + Google Search grounding to fetch real public info, branding, and color scheme for the state."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return None
    meta = STATE_BY_CODE.get(state_code.upper())
    if not meta:
        return None
    try:
        import google.auth
        from google import genai
        from google.genai import types

        project_id = os.environ.get("GCP_PROJECT_ID", "").strip()
        if not project_id:
            try:
                creds, det_proj = google.auth.default()
                project_id = (getattr(creds, "quota_project_id", None) or det_proj or "").strip()
            except Exception:
                project_id = ""

        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if project_id:
            client = genai.Client(vertexai=True, project=project_id, location="global")
        elif api_key:
            client = genai.Client(api_key=api_key)
        else:
            return None

        st_name = meta["name"]
        context_block = ""
        if extra_context.strip():
            context_block = (
                "\nADDITIONAL ADMIN-PROVIDED STATE INFORMATION & UPLOADED DOCUMENTS "
                "(prioritize and incorporate facts, colors, agency names, and policies from these):\n"
                f"{extra_context[:8000]}\n"
            )
        prompt = (
            f"Research the official publicly available State Veterans' Homes operated by the state of {st_name} "
            f"(agency: {meta['agency']}, official site: {meta['url']}), including its official state agency "
            f"visual identity, color scheme (hex codes), tagline/motto, and emblem motif.{context_block}\n"
            f"Return ONLY valid JSON (no markdown fences) with this exact schema:\n"
            f"{{\n"
            f'  "agency_name": "official state veterans agency name",\n'
            f'  "agency_abbr": "short abbreviation",\n'
            f'  "official_url": "official .gov URL for state veterans homes",\n'
            f'  "hq_phone": "official main phone number",\n'
            f'  "benefits_phone": "official admissions or benefits phone",\n'
            f'  "visiting_hours": "typical daily visiting hours",\n'
            f'  "theme": {{\n'
            f'    "primary": "#HEX6 official primary state/agency color",\n'
            f'    "primary_dark": "#HEX6 darker header shade",\n'
            f'    "accent": "#HEX6 official secondary/accent color",\n'
            f'    "gold": "#HEX6 emblem gold/highlight color",\n'
            f'    "tagline": "short official agency or state veterans tagline",\n'
            f'    "emblem_motif": "one of: star, lone_star, shield, sunburst, keystone, torch"\n'
            f'  }},\n'
            f'  "eligibility_summary": "2-3 plain-English sentences on veteran, spouse, Gold Star & residency eligibility (no legal statute numbers)",\n'
            f'  "fee_summary": "2 plain-English sentences on monthly fees, ability to pay, and 70%+ VA service-connected $0/month exemption (no legal statute numbers)",\n'
            f'  "required_documents": ["5 concise plain-English documents needed to apply"],\n'
            f'  "policy_highlights": ["4 concise plain-English highlights of the state veterans homes program"],\n'
            f'  "sources": [{{"title": "Official source title", "url": "https://..."}}],\n'
            f'  "homes": [\n'
            f'    {{\n'
            f'      "short_name": "City Home",\n'
            f'      "full_name": "Official Veterans Home Name",\n'
            f'      "city": "City",\n'
            f'      "county": "County Name",\n'
            f'      "street_address": "Full street address, City, ST ZIP",\n'
            f'      "admissions_phone": "(xxx) xxx-xxxx",\n'
            f'      "capacity": 120,\n'
            f'      "care_levels": ["Skilled Nursing", "Memory Care"],\n'
            f'      "accepts_spouses": true,\n'
            f'      "accepts_gold_star": true\n'
            f'    }}\n'
            f'  ]\n'
            f"}}\n"
            f"Include up to 6 real State Veterans' Homes in {st_name}. Use plain English with zero legal statute numbers."
        )

        def _call() -> Any:
            return client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                    temperature=0.1,
                ),
            )

        with ThreadPoolExecutor(max_workers=1) as ex:
            resp = ex.submit(_call).result(timeout=18.0)

        raw = (resp.text or "").strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not m:
            return None
        parsed = json.loads(m.group(0))
        homes_raw = parsed.get("homes") or []
        if not homes_raw:
            return None

        homes_out: list[dict[str, Any]] = []
        for idx, h in enumerate(homes_raw[:8]):
            cap = int(h.get("capacity") or 140)
            cap = max(min(cap, 800), 40)
            occ = int(round(cap * 0.91))
            slug = re.sub(r"[^a-z0-9]+", "_", str(h.get("city") or h.get("short_name") or f"home_{idx}").lower()).strip("_")
            hid = f"{state_code.lower()}_{slug or idx}"
            care_lvls = [str(c) for c in (h.get("care_levels") or ["Skilled Nursing", "Memory Care"]) if c]
            homes_out.append(
                _make_home(
                    hid=hid,
                    short_name=str(h.get("short_name") or f"{h.get('city', st_name)} Home"),
                    full_name=str(h.get("full_name") or f"{st_name} Veterans' Home — {h.get('city', '')}"),
                    city=str(h.get("city") or st_name),
                    county=str(h.get("county") or f"{st_name}"),
                    address=str(h.get("street_address") or f"{h.get('city', st_name)}, {state_code.upper()}"),
                    phone=str(h.get("admissions_phone") or parsed.get("hq_phone") or "1-800-827-1000"),
                    capacity=cap,
                    occupied=occ,
                    care_levels=care_lvls or ["Skilled Nursing"],
                    accepts_spouses=bool(h.get("accepts_spouses", True)),
                    accepts_gold_star=bool(h.get("accepts_gold_star", True)),
                    waitlisted=6 + (idx * 2),
                )
            )

        theme_raw = parsed.get("theme") or {}
        base_theme = _default_theme_for_state(state_code)
        for ck in ("primary", "primary_dark", "accent", "gold", "surface_tint"):
            san = _sanitize_hex_color(theme_raw.get(ck))
            if san:
                base_theme[ck] = san
        if theme_raw.get("tagline"):
            base_theme["tagline"] = str(theme_raw["tagline"]).strip()
        if theme_raw.get("emblem_motif") in ("star", "lone_star", "shield", "sunburst", "keystone", "torch"):
            base_theme["emblem_motif"] = str(theme_raw["emblem_motif"])
        base_theme["hero_gradient"] = (
            f"linear-gradient(135deg, {base_theme['primary_dark']} 0%, "
            f"{base_theme['primary']} 58%, {base_theme['accent']} 100%)"
        )

        cfg = {
            "state_code": state_code.upper(),
            "state_name": st_name,
            "agency_name": str(parsed.get("agency_name") or meta["agency"]),
            "agency_abbr": str(parsed.get("agency_abbr") or meta["abbr"]),
            "portal_title": f"{st_name} Veterans' Care Portal",
            "homes_plural": f"{st_name} State Veterans' Homes",
            "official_url": str(parsed.get("official_url") or meta["url"]),
            "hq_phone": str(parsed.get("hq_phone") or "1-800-827-1000"),
            "benefits_phone": str(parsed.get("benefits_phone") or parsed.get("hq_phone") or "1-800-827-1000"),
            "visiting_hours": str(parsed.get("visiting_hours") or "8:00 AM – 8:00 PM daily"),
            "source_mode": "live_web_grounded",
            "last_updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "eligibility_summary": str(parsed.get("eligibility_summary") or ""),
            "fee_summary": str(parsed.get("fee_summary") or ""),
            "required_documents": [str(x) for x in (parsed.get("required_documents") or [])][:6],
            "policy_highlights": [str(x) for x in (parsed.get("policy_highlights") or [])][:5],
            "sources": parsed.get("sources") or [{"title": f"{meta['agency']} Official Site", "url": meta["url"]}],
            "theme": base_theme,
            "homes": homes_out,
        }
        try:
            _cache_path(state_code).write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        except Exception:
            pass
        return cfg
    except Exception:
        return None


def _merge_custom_overlay_into_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Attach theme, custom admin info, and uploaded state documents into a state config dict."""
    code = str(cfg.get("state_code") or DEFAULT_STATE_CODE).upper()
    out = dict(cfg)
    theme = dict(_default_theme_for_state(code))
    if isinstance(out.get("theme"), dict):
        theme.update({k: v for k, v in out["theme"].items() if v})

    overlay = _load_custom_overlay(code)
    cinfo = overlay.get("custom_info") or {}
    docs = overlay.get("uploaded_documents") or []

    # Apply text overrides
    for field in (
        "portal_title",
        "agency_name",
        "agency_abbr",
        "hq_phone",
        "benefits_phone",
        "official_url",
        "visiting_hours",
        "eligibility_summary",
        "fee_summary",
    ):
        if cinfo.get(field):
            out[field] = cinfo[field]

    if cinfo.get("tagline"):
        theme["tagline"] = cinfo["tagline"]
    for ck in ("primary", "primary_dark", "accent", "gold", "surface_tint"):
        if cinfo.get(f"theme_{ck}"):
            theme[ck] = cinfo[f"theme_{ck}"]
    if cinfo.get("custom_logo_url"):
        theme["logo_url"] = cinfo["custom_logo_url"]
    if cinfo.get("custom_seal_url"):
        theme["seal_url"] = cinfo["custom_seal_url"]

    theme["hero_gradient"] = (
        f"linear-gradient(135deg, {theme['primary_dark']} 0%, "
        f"{theme['primary']} 58%, {theme['accent']} 100%)"
    )

    out["theme"] = theme
    out["custom_info"] = cinfo
    out["admin_notes"] = cinfo.get("admin_notes", "")
    # Expose document list without huge raw extracted_text blobs in UI payloads
    out["uploaded_documents"] = [
        {k: v for k, v in d.items() if k != "extracted_text"}
        for d in docs
    ]
    return out


def discover_and_reconfigure_state(
    state_code: str,
    custom_info: dict[str, Any] | None = None,
    refresh_from_web: bool = True,
) -> dict[str, Any]:
    """Use state selection, admin notes, and uploaded state docs to discover branding/policies and reconfigure portal."""
    code = (state_code or DEFAULT_STATE_CODE).strip().upper()
    if code not in STATE_BY_CODE:
        raise ValueError(f"Unsupported state code '{code}'")

    if custom_info:
        save_state_custom_info(code, custom_info)

    overlay = _load_custom_overlay(code)
    cinfo = overlay.get("custom_info") or {}
    docs = overlay.get("uploaded_documents") or []

    # Build combined context from admin notes + extracted text of uploaded state documents
    context_parts: list[str] = []
    if cinfo.get("admin_notes"):
        context_parts.append(f"Admin Notes:\n{cinfo['admin_notes']}")
    for d in docs:
        txt = (d.get("extracted_text") or "").strip()
        if txt:
            context_parts.append(f"Uploaded Document ({d.get('filename')}):\n{txt[:3000]}")
    combined_ctx = "\n\n".join(context_parts)

    # Extract any explicit hex colors or phone numbers from uploaded docs/notes for deterministic offline enrichment too
    if combined_ctx:
        found_hex = re.findall(r"#[0-9a-fA-F]{6}", combined_ctx)
        if found_hex and not cinfo.get("theme_primary"):
            cinfo["theme_primary"] = found_hex[0].upper()
            if len(found_hex) > 1 and not cinfo.get("theme_accent"):
                cinfo["theme_accent"] = found_hex[1].upper()
            overlay["custom_info"] = cinfo
            _save_custom_overlay(code, overlay)

    live_cfg = None
    if refresh_from_web or combined_ctx:
        live_cfg = _research_state_via_gemini_search(code, extra_context=combined_ctx)

    set_active_state_code(code)
    if live_cfg:
        return _merge_custom_overlay_into_config(live_cfg)
    return get_state_config(code, refresh_from_web=False)


def get_state_config(
    state_code: str = DEFAULT_STATE_CODE,
    refresh_from_web: bool = False,
    allow_live_research: bool = True,
) -> dict[str, Any]:
    """Return full state configuration (live Google-Search grounded, cached, or curated verified)."""
    code = (state_code or DEFAULT_STATE_CODE).strip().upper()
    if code not in STATE_BY_CODE:
        code = DEFAULT_STATE_CODE

    # 1. If explicit web refresh requested (non-IL or explicit refresh), try live Gemini Google Search grounding
    if refresh_from_web:
        live_cfg = _research_state_via_gemini_search(code)
        if live_cfg:
            return _merge_custom_overlay_into_config(live_cfg)

    # 2. Check cached web-grounded config on disk (for any non-IL state)
    cpath = _cache_path(code)
    if code != "IL" and cpath.exists():
        try:
            cached = json.loads(cpath.read_text(encoding="utf-8"))
            cached["source_mode"] = "cached_web_grounded"
            return _merge_custom_overlay_into_config(cached)
        except Exception:
            pass

    # 3. Check curated verified state packs (instant, rich, accurate)
    if code in CURATED_STATE_PACKS:
        return _merge_custom_overlay_into_config(dict(CURATED_STATE_PACKS[code]))

    # 4. For any of the other 40 states, automatically run live Gemini + Google Search grounding (unless fast preview)
    if allow_live_research:
        live_cfg = _research_state_via_gemini_search(code)
        if live_cfg:
            return _merge_custom_overlay_into_config(live_cfg)

    # 5. Safe deterministic fallback if offline / fast preview / no API key
    return _merge_custom_overlay_into_config(_build_generic_state_fallback(code))


def list_all_states_summary() -> list[dict[str, Any]]:
    """Return all 50 U.S. states with readiness indicator for the State Configuration Selector."""
    out = []
    for s in US_STATES:
        code = s["code"]
        has_cache = _cache_path(code).exists()
        is_curated = code in CURATED_STATE_PACKS
        theme = _default_theme_for_state(code)
        out.append(
            {
                "code": code,
                "name": s["name"],
                "agency": s["agency"],
                "abbr": s["abbr"],
                "url": s["url"],
                "primary_color": theme["primary"],
                "accent_color": theme["accent"],
                "pack_status": "cached_web" if has_cache else ("curated" if is_curated else "live_research"),
            }
        )
    return out
