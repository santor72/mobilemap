from functools import lru_cache
import re

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


LineClassMode = str  # "backbone" | "all"


def parse_simplify_table(raw: str) -> list[tuple[int, float]]:
    """Parse 'zoom:meters,...' into sorted (zoom, meters) pairs."""
    pairs: list[tuple[int, float]] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        zoom_s, meters_s = part.split(":", 1)
        pairs.append((int(zoom_s.strip()), float(meters_s.strip())))
    pairs.sort(key=lambda p: p[0])
    return pairs


def parse_line_classes_table(raw: str) -> list[tuple[int, LineClassMode]]:
    """Parse 'zoom:backbone|all,...' into sorted (zoom, mode) pairs."""
    pairs: list[tuple[int, LineClassMode]] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        zoom_s, mode_s = part.split(":", 1)
        mode = mode_s.strip().lower()
        if mode not in ("backbone", "all"):
            raise ValueError(
                f"Invalid GIS_LINE_CLASSES_BY_ZOOM mode '{mode_s.strip()}'; "
                "expected backbone|all"
            )
        pairs.append((int(zoom_s.strip()), mode))
    pairs.sort(key=lambda p: p[0])
    return pairs


def parse_layer_name_list(raw: str) -> list[str]:
    """Parse comma-separated GIS layer names; keep original spelling."""
    out: list[str] = []
    seen: set[str] = set()
    for part in (raw or "").split(","):
        name = part.strip()
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out


def parse_icon_name_list(raw: str) -> list[str]:
    """Parse comma-separated icon names; normalize like sync naming."""
    out: list[str] = []
    seen: set[str] = set()
    for part in (raw or "").split(","):
        name = part.strip().lower().replace(" ", "_").replace(".", "")
        name = re.sub(r"[^a-z0-9_]+", "_", name).strip("_")
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    map_provider: str = Field(default="yandex21", alias="MAP_PROVIDER")
    yandex_maps_api_key: str = Field(default="", alias="YANDEX_MAPS_API_KEY")

    auth_username: str = Field(default="", alias="AUTH_USERNAME")
    auth_password: str = Field(default="", alias="AUTH_PASSWORD")

    gis_base_url: str = Field(default="", alias="GIS_BASE_URL")
    gis_api_token: str = Field(default="", alias="GIS_API_TOKEN")
    gis_timeout_seconds: float = Field(default=20.0, alias="GIS_TIMEOUT_SECONDS")

    gis_point_detail_zoom: int = Field(default=15, alias="GIS_POINT_DETAIL_ZOOM")
    # Equipment layer: node titles are drawn from this zoom up. Below it, hover only.
    equipment_label_min_zoom: int = Field(
        default=13, ge=0, le=23, alias="EQUIPMENT_LABEL_MIN_ZOOM"
    )
    # Optional mid LOD: when set with GIS_POINT_OVERVIEW_ICONS_SECOND (must be < DETAIL),
    # zoom >= SECOND → first ∪ second; zoom >= DETAIL → all points.
    # First list (OVERVIEW_ICONS) stays visible at every zoom (subset of later rungs).
    gis_point_detail_zoom_second: int | None = Field(
        default=None, alias="GIS_POINT_DETAIL_ZOOM_SECOND"
    )
    gis_point_icon_size: int = Field(default=32, alias="GIS_POINT_ICON_SIZE")
    gis_point_circle_size: int = Field(default=22, alias="GIS_POINT_CIRCLE_SIZE")
    gis_point_fixed_size_max_zoom: int = Field(
        default=15, alias="GIS_POINT_FIXED_SIZE_MAX_ZOOM"
    )
    # When true: always GIS_POINT_ICON_SIZE / CIRCLE_SIZE (ignore zoom + iconScale)
    gis_point_icon_fixed: bool = Field(default=False, alias="GIS_POINT_ICON_FIXED")
    gis_max_point_count: int = Field(default=300, alias="GIS_MAX_POINT_COUNT")
    # Comma-separated icon_name allowlist always included while filter is on.
    # Empty = no overview filter below DETAIL. Requires icon_uuid after sync/icons.
    gis_point_overview_icons: str = Field(default="", alias="GIS_POINT_OVERVIEW_ICONS")
    gis_point_overview_icons_second: str = Field(
        default="", alias="GIS_POINT_OVERVIEW_ICONS_SECOND"
    )

    gis_max_line_vertices: int = Field(default=5000, alias="GIS_MAX_LINE_VERTICES")
    gis_line_simplify_meters: str = Field(
        default="0:50,12:20,14:8,16:2,18:0",
        alias="GIS_LINE_SIMPLIFY_METERS",
    )
    # LOD for line classes (PostGIS): below threshold — backbone only; then all.
    # Zoom breakpoints align with simplify table (12 overview → 13+ detail).
    gis_line_classes_by_zoom: str = Field(
        default="0:backbone,13:all",
        alias="GIS_LINE_CLASSES_BY_ZOOM",
    )
    gis_initial_radius_km: float = Field(default=20.0, alias="GIS_INITIAL_RADIUS_KM")

    line_render: str = Field(default="vector", alias="LINE_RENDER")
    tile_cache_dir: str = Field(
        default="/var/lib/mobilemap/tiles", alias="TILE_CACHE_DIR"
    )
    # Extra GIS layer names for the poles overlay, comma-separated.
    # Built-in names below are always included, so an older .env value
    # (`Линии столбов` only) still keeps «Столбы-Дмитров» off by default.
    line_tile_poles_layer_name: str = Field(
        default="Линии столбов,Столбы-Дмитров",
        alias="LINE_TILE_POLES_LAYER_NAME",
    )
    tile_z_min: int = Field(default=10, alias="TILE_Z_MIN")
    tile_z_max: int = Field(default=15, alias="TILE_Z_MAX")

    data_source: str = Field(default="gis", alias="DATA_SOURCE")
    database_url: str = Field(default="", alias="DATABASE_URL")
    sync_token: str = Field(default="", alias="SYNC_TOKEN")

    optics_source_url: str = Field(default="", alias="OPTICS_SOURCE_URL")
    optics_source_token: str = Field(default="", alias="OPTICS_SOURCE_TOKEN")
    optics_source_timeout_seconds: float = Field(
        default=120.0, alias="OPTICS_SOURCE_TIMEOUT_SECONDS"
    )

    # NOC port graph. Header sent to NOC is Private-Token.
    # Empty URL, token, or endpoint skips the topology pipeline.
    noc_url: str = Field(default="", alias="NOC_URL")
    noc_private_token: str = Field(default="", alias="NOC_Private-Token")
    noc_topology_endpoint: str = Field(default="", alias="NOC_TOPOLOGY_ENDPOINT")
    noc_timeout_seconds: float = Field(default=60.0, alias="NOC_TIMEOUT_SECONDS")
    # Self-signed NOC installs need false. Default true.
    noc_tls_verify: bool = Field(default=True, alias="NOC_TLS_VERIFY")

    asset_cache_dir: str = Field(default="/tmp/mobilemap-assets", alias="ASSET_CACHE_DIR")

    # Vision naming for icons (same names as get_iconname.py)
    open_api_key: str = Field(default="", alias="OPEN_API_KEY")
    open_api_base: str = Field(default="", alias="OPEN_API_BASE")
    model_name: str = Field(default="", alias="MODEL_NAME")
    sync_icons: bool = Field(default=True, alias="SYNC_ICONS")
    line_class_tolerance_m: float = Field(default=20.0, alias="LINE_CLASS_TOLERANCE_M")

    @field_validator("gis_point_detail_zoom_second", mode="before")
    @classmethod
    def _empty_second_zoom(cls, value: object) -> object:
        if value is None or value == "":
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def simplify_table(self) -> list[tuple[int, float]]:
        return parse_simplify_table(self.gis_line_simplify_meters)

    @property
    def line_tile_poles_layer_names(self) -> list[str]:
        """GIS line layers rendered as the poles overlay and unchecked by default."""
        builtin = "Линии столбов,Столбы-Дмитров"
        return parse_layer_name_list(f"{builtin},{self.line_tile_poles_layer_name}")

    @property
    def point_overview_icons(self) -> list[str]:
        return parse_icon_name_list(self.gis_point_overview_icons)

    @property
    def point_overview_icons_second(self) -> list[str]:
        return parse_icon_name_list(self.gis_point_overview_icons_second)

    @property
    def point_second_lod_active(self) -> bool:
        """Mid overview rung: SECOND icons set and SECOND zoom strictly below DETAIL."""
        z2 = self.gis_point_detail_zoom_second
        return (
            bool(self.point_overview_icons_second)
            and z2 is not None
            and z2 < self.gis_point_detail_zoom
        )

    def point_overview_allowlist(self, zoom: int) -> list[str] | None:
        """icon_name allowlist for zoom, or None if no filter (all points).

        Progressive reveal (earlier lists stay visible at higher zooms):
          zoom >= DETAIL → None (all points)
          zoom >= SECOND (if mid LOD on) → first ∪ second
          else if first non-empty → first
          else → None
        """
        z_detail = self.gis_point_detail_zoom
        if zoom >= z_detail:
            return None

        first = self.point_overview_icons
        second = self.point_overview_icons_second
        if self.point_second_lod_active:
            z2 = self.gis_point_detail_zoom_second
            assert z2 is not None
            if zoom >= z2:
                seen: set[str] = set()
                out: list[str] = []
                for name in [*first, *second]:
                    if name not in seen:
                        seen.add(name)
                        out.append(name)
                return out if out else None
        if first:
            return first
        return None

    def overview_icon_filter_active(self, zoom: int) -> bool:
        """True when overview icon allowlist should restrict points."""
        return self.point_overview_allowlist(zoom) is not None

    def points_interactive_at_zoom(self, zoom: int) -> bool:
        """Whether point markers should accept clicks at this zoom."""
        if self.point_overview_allowlist(zoom) is not None:
            return True
        return zoom >= self.gis_point_detail_zoom

    @property
    def line_classes_table(self) -> list[tuple[int, LineClassMode]]:
        return parse_line_classes_table(self.gis_line_classes_by_zoom)

    @property
    def line_render_mode(self) -> str:
        mode = (self.line_render or "vector").strip().lower()
        return mode if mode in ("vector", "raster") else "vector"

    def simplify_tolerance_meters(self, zoom: int) -> float:
        table = self.simplify_table
        if not table:
            return 0.0
        chosen = table[0][1]
        for z, meters in table:
            if z <= zoom:
                chosen = meters
            else:
                break
        return chosen

    def line_class_mode(self, zoom: int) -> LineClassMode:
        """Which line classes to return at zoom. Default all if table empty."""
        table = self.line_classes_table
        if not table:
            return "all"
        chosen: LineClassMode = table[0][1]
        for z, mode in table:
            if z <= zoom:
                chosen = mode
            else:
                break
        return chosen


@lru_cache
def get_settings() -> Settings:
    return Settings()
