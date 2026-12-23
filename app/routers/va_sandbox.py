"""REST API routes for Federal VA Lighthouse Sandbox Tier 1 (API Key) & Tier 2 (OAuth ACG)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.services.shift_profiles import SESSION_COOKIE_NAME, resolve_session_id
from app.services.va_sandbox.ccg_oauth import fetch_ccg_access_token
from app.services.va_sandbox.client import AsyncRateLimiter, VASandboxClient
from app.services.va_sandbox.models import (
    DemographicMatchV2Request,
    DocumentUploadMetadata,
    TelemetryMetadata,
    VeteranConfirmationRequest,
)
from app.services.va_sandbox.tier1_services import (
    BenefitsIntakeService,
    BenefitsReferenceDataService,
    VeteranConfirmationService,
)
from app.services.va_sandbox.tier2_services import (
    BenefitsClaimsService,
    ServiceHistoryEligibilityService,
)
from app.services.va_sandbox.token_store import VAOAuthTokenStore

router = APIRouter(prefix="/api/va", tags=["VA Lighthouse Sandbox"])

_SHARED_RATE_LIMITER = AsyncRateLimiter(max_per_minute=50)
_TELEMETRY_HOOK: Callable[[TelemetryMetadata], None] | None = None


def set_va_telemetry_hook(hook: Callable[[TelemetryMetadata], None] | None) -> None:
    """Register optional Studio telemetry HUD callback for every upstream VA call."""
    global _TELEMETRY_HOOK
    _TELEMETRY_HOOK = hook


def _build_client() -> VASandboxClient:
    settings = get_settings()
    return VASandboxClient(
        settings,
        rate_limiter=_SHARED_RATE_LIMITER,
        on_telemetry=_TELEMETRY_HOOK,
    )


def _handle_service_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, ValueError):
        msg = str(exc)
        status = 503 if "is not configured" in msg else 400
        return HTTPException(status_code=status, detail=msg)
    return HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# Tier 1: API-Key Endpoints (Zero OAuth)
# ---------------------------------------------------------------------------
@router.post("/tier1/veteran-confirmation")
async def tier1_veteran_confirmation(req: VeteranConfirmationRequest) -> dict[str, Any]:
    """Live Title 38 Veteran Confirmation via POST /services/veteran-confirmation/v1/status."""
    settings = get_settings()
    svc = VeteranConfirmationService(settings, _build_client())
    try:
        env = await svc.confirm_status(req)
    except (RuntimeError, ValueError) as exc:
        raise _handle_service_exception(exc) from exc
    return env.model_dump()


@router.get("/tier1/reference-data/{dataset}")
async def tier1_reference_data(
    dataset: str,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    bypass_cache: Annotated[bool, Query()] = False,
) -> dict[str, Any]:
    """Live Benefits Reference Data lookup with 15-min TTL cache & bypass_cache toggle."""
    settings = get_settings()
    svc = BenefitsReferenceDataService(settings, _build_client())
    try:
        env = await svc.get_dataset(
            dataset, page=page, page_size=page_size, bypass_cache=bypass_cache
        )
    except (RuntimeError, ValueError) as exc:
        raise _handle_service_exception(exc) from exc
    return env.model_dump()


@router.post("/tier1/intake/upload")
async def tier1_intake_upload(
    veteranFirstName: Annotated[str, Form()] = "Alfredo",
    veteranLastName: Annotated[str, Form()] = "Armstrong",
    fileNumber: Annotated[str, Form()] = "796123456",
    zipCode: Annotated[str, Form()] = "78664",
    docType: Annotated[str, Form()] = "21-526EZ",
    businessLine: Annotated[str, Form()] = "CMP",
    file: Annotated[UploadFile | None, File()] = None,
) -> dict[str, Any]:
    """Live 3-step VA Benefits Intake upload (POST /uploads -> PUT presigned location)."""
    settings = get_settings()
    metadata = DocumentUploadMetadata(
        veteranFirstName=veteranFirstName,
        veteranLastName=veteranLastName,
        fileNumber=fileNumber,
        zipCode=zipCode,
        docType=docType,
        businessLine=businessLine,
    )
    pdf_bytes: bytes | None = None
    filename = "synthetic_claim_packet.pdf"
    if file is not None:
        pdf_bytes = await file.read()
        filename = file.filename or filename
        if pdf_bytes and not pdf_bytes.startswith(b"%PDF"):
            raise HTTPException(status_code=400, detail="Uploaded document must be a valid PDF.")

    svc = BenefitsIntakeService(settings, _build_client())
    try:
        return await svc.upload_document(metadata, pdf_bytes=pdf_bytes, filename=filename)
    except (RuntimeError, ValueError) as exc:
        raise _handle_service_exception(exc) from exc


@router.get("/tier1/intake/{guid}")
async def tier1_intake_status(guid: str) -> dict[str, Any]:
    """Poll live VA Benefits Intake status for a submission GUID."""
    settings = get_settings()
    svc = BenefitsIntakeService(settings, _build_client())
    try:
        env = await svc.get_upload_status(guid)
    except (RuntimeError, ValueError) as exc:
        raise _handle_service_exception(exc) from exc
    return env.model_dump()


# ---------------------------------------------------------------------------
# Server-to-Server OAuth 2.0 Client Credentials Grant (CCG — Zero ID.me, Zero Callback)
# ---------------------------------------------------------------------------
@router.post("/ccg/veteran-profile")
async def ccg_veteran_profile(req: DemographicMatchV2Request) -> dict[str, Any]:
    """Server-to-server VA Verification v2 lookup (status, service history, rating, benefits) via RS256 CCG."""
    settings = get_settings()
    client = _build_client()
    try:
        access_token, token_telemetry = await fetch_ccg_access_token(settings, client)
        svc = ServiceHistoryEligibilityService(settings, client)
        result = await svc.get_ccg_veteran_profile(req, access_token)
    except (RuntimeError, ValueError) as exc:
        raise _handle_service_exception(exc) from exc
    if token_telemetry is not None:
        result["token_exchange_telemetry"] = token_telemetry
    return result


# ---------------------------------------------------------------------------
# Tier 2: OAuth 2.0 ACG Endpoints (Session-Gated Server-Side Tokens)
# ---------------------------------------------------------------------------
def _require_va_token(request: Request, provider: str) -> str | JSONResponse:
    settings = get_settings()
    if settings.demo_mode.upper() != "LIVE":
        raise HTTPException(
            status_code=503,
            detail="VA Sandbox Tier 2 calls require DEMO_MODE=LIVE (zero-mock policy).",
        )
    sid = resolve_session_id(request.cookies.get(SESSION_COOKIE_NAME))
    token = (
        VAOAuthTokenStore(settings).get_access_token(session_id=sid, provider=provider)  # type: ignore[arg-type]
        if sid != "default"
        else None
    )
    if not token:
        return JSONResponse(
            {
                "ok": False,
                "auth_required": True,
                "provider": provider,
                "login_url": f"/auth/va/{provider}/login",
                "message": f"Sign in with VA Sandbox ({provider}) to retrieve live Veteran data.",
            },
            status_code=401,
        )
    return token


@router.get("/tier2/veteran-profile")
async def tier2_veteran_profile(request: Request) -> JSONResponse:
    """Retrieve live Service History, Combined Disability Rating, Enrolled Benefits & 38 CFR § 51.41 status."""
    token_or_resp = _require_va_token(request, "verification")
    if isinstance(token_or_resp, JSONResponse):
        return token_or_resp
    settings = get_settings()
    svc = ServiceHistoryEligibilityService(settings, _build_client())
    try:
        result = await svc.get_veteran_profile(token_or_resp)
    except (RuntimeError, ValueError) as exc:
        raise _handle_service_exception(exc) from exc
    return JSONResponse(result)


@router.get("/tier2/claims")
async def tier2_claims_list(request: Request) -> JSONResponse:
    """Retrieve live Benefits Claims v1 list for the OAuth-authenticated synthetic Veteran."""
    token_or_resp = _require_va_token(request, "claims")
    if isinstance(token_or_resp, JSONResponse):
        return token_or_resp
    rep_headers = {
        k: request.headers.get(k, "")
        for k in ("X-VA-SSN", "X-VA-First-Name", "X-VA-Last-Name", "X-VA-Birth-Date")
        if request.headers.get(k)
    }
    settings = get_settings()
    svc = BenefitsClaimsService(settings, _build_client())
    try:
        env = await svc.list_claims(token_or_resp, rep_headers=rep_headers or None)
    except (RuntimeError, ValueError) as exc:
        raise _handle_service_exception(exc) from exc
    return JSONResponse(env.model_dump())


@router.get("/tier2/claims/{claim_id}")
async def tier2_claim_detail(claim_id: str, request: Request) -> JSONResponse:
    """Retrieve a single live Benefits Claim v1 record by ID."""
    token_or_resp = _require_va_token(request, "claims")
    if isinstance(token_or_resp, JSONResponse):
        return token_or_resp
    settings = get_settings()
    svc = BenefitsClaimsService(settings, _build_client())
    try:
        env = await svc.get_claim(claim_id, token_or_resp)
    except (RuntimeError, ValueError) as exc:
        raise _handle_service_exception(exc) from exc
    return JSONResponse(env.model_dump())
