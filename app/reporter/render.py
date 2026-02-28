"""
Daily Report Renderer

Generates daily reports using Jinja2 templates
"""
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy import text
from jinja2 import Template, Environment, FileSystemLoader, select_autoescape

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class DailyReportRenderer:
    """Render daily report from metrics and conclusions"""

    def __init__(self, db: Session):
        """
        Args:
            db: Database session
        """
        self.db = db
        self.template_dir = Path(__file__).parent.parent.parent / "templates"
        self.output_dir = Path(settings.reports_output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Setup Jinja2 environment
        self.env = Environment(
            loader=FileSystemLoader(self.template_dir),
            autoescape=select_autoescape(),
            trim_blocks=True,
            lstrip_blocks=True,
        )

        # Add custom filters
        self.env.filters["format_pct"] = self._format_pct
        self.env.filters["format_usd"] = self._format_usd
        self.env.filters["format_number"] = self._format_number

    def generate(
        self,
        asof: date,
        output_formats: List[str] = ["md"],
        language: str = "zh"
    ) -> Dict[str, Any]:
        """
        Generate daily report

        Args:
            asof: Report date
            output_formats: List of formats (md, html, pdf)
            language: Language (zh, en)

        Returns:
            Dict with paths to generated files
        """
        logger.info(f"Generating daily report for {asof}")

        # Gather all data
        data = self._gather_report_data(asof)

        # Add metadata
        data["asof"] = asof
        data["generated_at"] = datetime.utcnow()
        data["window_desc"] = self._get_window_desc(asof)
        data["data_status"] = self._check_data_status(data)
        data["language"] = language

        # Render markdown
        md_content = self._render_markdown(data)
        md_path = self._save_report(asof, "md", md_content) if "md" in output_formats else None

        # Render HTML (optional)
        html_path = None
        if "html" in output_formats:
            html_content = self._render_html(data)
            html_path = self._save_report(asof, "html", html_content)

        # Render PDF (optional - requires weasyprint)
        pdf_path = None
        if "pdf" in output_formats:
            pdf_path = self._render_pdf(asof, html_content if html_content else md_content)

        # Generate charts
        from ..charts.daily import DailyChartGenerator
        chart_gen = DailyChartGenerator(self.db)
        charts = chart_gen.generate_all(asof)

        # Save to database
        self._save_artifact(asof, {
            "md_path": md_path,
            "html_path": html_path,
            "pdf_path": pdf_path,
            "charts": charts,
        })

        return {
            "md_path": md_path,
            "html_path": html_path,
            "pdf_path": pdf_path,
            "assets": {
                "charts": [c["path"] for c in charts],
                "chart_count": len(charts),
            }
        }

    def _gather_report_data(self, asof: date) -> Dict[str, Any]:
        """Gather all data needed for report"""
        # Get conclusions
        from ..conclusions.engine import ConclusionsEngine
        engine = ConclusionsEngine(self.db)
        conclusions = engine.generate(asof)

        # Get metrics
        market_metrics = self._fetch_market_metrics(asof)
        tradfi_metrics = self._fetch_tradfi_metrics(asof)
        asset_metrics = self._fetch_asset_metrics(asof)

        # Get top gainers/losers
        top_gainers, top_losers = self._get_top_movers(asof)

        # Get events
        events = self._get_events(asof)

        # Get charts (will be generated separately)
        # Just get placeholder paths for now
        charts = []

        return {
            "conclusions": conclusions,
            "market": market_metrics or {},
            "tradfi": tradfi_metrics or {},
            "assets": asset_metrics or {},
            "top_gainers": top_gainers,
            "top_losers": top_losers,
            "events": events,
            "charts": charts,
            "btc": asset_metrics.get("BTC", {}),
            "eth": asset_metrics.get("ETH", {}),
        }

    def _fetch_market_metrics(self, asof: date) -> Optional[Dict[str, Any]]:
        """Fetch market metrics"""
        query = text("""
            SELECT
                total_mcap_usd, total_volume_usd,
                btc_dominance, eth_dominance,
                top20_ret_median, advancers, decliners,
                fear_greed, liq_total_1d, oi_total_chg_1d
            FROM market_metrics_daily
            WHERE asof_date = :asof
        """)
        result = self.db.execute(query, {"asof": asof}).fetchone()
        if result:
            return {
                "total_mcap_usd": float(result.total_mcap_usd) if result.total_mcap_usd else None,
                "total_volume_usd": float(result.total_volume_usd) if result.total_volume_usd else None,
                "btc_dominance": float(result.btc_dominance) if result.btc_dominance else None,
                "eth_dominance": float(result.eth_dominance) if result.eth_dominance else None,
                "top20_ret_median": float(result.top20_ret_median) if result.top20_ret_median else None,
                "advancers": result.advancers,
                "decliners": result.decliners,
                "fear_greed": float(result.fear_greed) if result.fear_greed else None,
            }
        return None

    def _fetch_tradfi_metrics(self, asof: date) -> Optional[Dict[str, Any]]:
        """Fetch TradFi metrics"""
        query = text("""
            SELECT
                spx_close, spx_ret_1d, spx_ret_7d,
                ndx_close, ndx_ret_1d, ndx_ret_7d,
                dxy_close, dxy_ret_1d,
                us10y_close, us10y_chg_bp_1d,
                gold_close, gold_ret_1d
            FROM tradfi_metrics_daily
            WHERE asof_date = :asof
        """)
        result = self.db.execute(query, {"asof": asof}).fetchone()
        if result:
            return {
                "spx": {
                    "last": float(result.spx_close) if result.spx_close else None,
                    "ret_1d": float(result.spx_ret_1d) if result.spx_ret_1d else None,
                    "ret_7d": float(result.spx_ret_7d) if result.spx_ret_7d else None,
                },
                "ndx": {
                    "last": float(result.ndx_close) if result.ndx_close else None,
                    "ret_1d": float(result.ndx_ret_1d) if result.ndx_ret_1d else None,
                    "ret_7d": float(result.ndx_ret_7d) if result.ndx_ret_7d else None,
                },
                "dxy": {
                    "last": float(result.dxy_close) if result.dxy_close else None,
                    "ret_1d": float(result.dxy_ret_1d) if result.dxy_ret_1d else None,
                },
            }
        return None

    def _fetch_asset_metrics(self, asof: date) -> Dict[str, Any]:
        """Fetch asset metrics for key assets"""
        query = text("""
            SELECT a.symbol, am.*
            FROM asset_metrics_daily am
            JOIN asset a ON am.asset_id = a.asset_id
            WHERE am.asof_date = :asof
            AND a.symbol IN ('BTC', 'ETH')
        """)
        results = self.db.execute(query, {"asof": asof}).fetchall()

        metrics = {}
        for row in results:
            metrics[row.symbol] = {
                "close_usd": float(row.close_usd) if row.close_usd else None,
                "ret_1d": float(row.ret_1d) if row.ret_1d else None,
                "ret_7d": float(row.ret_7d) if row.ret_7d else None,
                "volume_usd": float(row.volume_usd_1d) if row.volume_usd_1d else None,
            }

        return metrics

    def _get_top_movers(self, asof: date, top_n: int = 5) -> tuple[List[Dict], List[Dict]]:
        """Get top gainers and losers"""
        gainers_query = text("""
            SELECT a.symbol, am.ret_1d, am.volume_usd_1d
            FROM asset_metrics_daily am
            JOIN asset a ON am.asset_id = a.asset_id
            WHERE am.asof_date = :asof
            AND am.ret_1d IS NOT NULL
            ORDER BY am.ret_1d DESC
            LIMIT :n
        """)
        gainers = self.db.execute(gainers_query, {"asof": asof, "n": top_n}).fetchall()

        losers_query = text("""
            SELECT a.symbol, am.ret_1d, am.volume_usd_1d
            FROM asset_metrics_daily am
            JOIN asset a ON am.asset_id = a.asset_id
            WHERE am.asof_date = :asof
            AND am.ret_1d IS NOT NULL
            ORDER BY am.ret_1d ASC
            LIMIT :n
        """)
        losers = self.db.execute(losers_query, {"asof": asof, "n": top_n}).fetchall()

        gainers_list = [
            {
                "symbol": row.symbol,
                "ret_1d": float(row.ret_1d) * 100,
                "volume_usd": float(row.volume_usd_1d) if row.volume_usd_1d else None,
            }
            for row in gainers
        ]

        losers_list = [
            {
                "symbol": row.symbol,
                "ret_1d": float(row.ret_1d) * 100,
                "volume_usd": float(row.volume_usd_1d) if row.volume_usd_1d else None,
            }
            for row in losers
        ]

        return gainers_list, losers_list

    def _get_events(self, asof: date) -> Dict[str, List[Dict]]:
        """Get macro events and token unlocks"""
        # Get macro events
        start_ts = datetime.combine(asof, datetime.min.time())
        end_ts = datetime.combine(asof + timedelta(days=1), datetime.min.time())

        macro_query = text("""
            SELECT ts, region, title, importance
            FROM events_macro_raw
            WHERE ts >= :start AND ts < :end
            ORDER BY importance DESC, ts
        """)
        macro_results = self.db.execute(
            macro_query, {"start": start_ts, "end": end_ts}
        ).fetchall()

        macro_events = [
            {
                "ts_local": r.ts.strftime("%H:%M") if r.ts else "",
                "title": r.title,
                "importance": r.importance,
            }
            for r in macro_results
        ]

        # Get unlocks
        unlock_query = text("""
            SELECT a.symbol, eu.amount_usd, eu.percent_circulating, eu.ts
            FROM events_unlock_raw eu
            JOIN asset a ON eu.asset_id = a.asset_id
            WHERE eu.ts >= :start AND eu.ts < :end
            ORDER BY eu.amount_usd DESC
        """)
        unlock_results = self.db.execute(
            unlock_query, {"start": start_ts, "end": end_ts}
        ).fetchall()

        unlocks = [
            {
                "symbol": r.symbol,
                "amount_usd": float(r.amount_usd) if r.amount_usd else None,
                "percent_circulating": float(r.percent_circulating) if r.percent_circulating else None,
                "ts_local": r.ts.strftime("%H:%M") if r.ts else "",
            }
            for r in unlock_results
        ]

        return {
            "macro": macro_events,
            "unlocks": unlocks,
        }

    def _get_window_desc(self, asof: date) -> str:
        """Get data window description"""
        prev_day = asof - timedelta(days=7)
        return f"{prev_day} ~ {asof} (Asia/Taipei)"

    def _check_data_status(self, data: Dict) -> str:
        """Check data completeness"""
        missing = []
        if not data.get("market"):
            missing.append("market")
        if not data.get("tradfi"):
            missing.append("tradfi")

        if missing:
            return f"Partial (missing: {', '.join(missing)})"
        return "Complete"

    def _render_markdown(self, data: Dict[str, Any]) -> str:
        """Render markdown report"""
        template = self.env.get_template("daily_report.md.j2")
        return template.render(**data)

    def _render_html(self, data: Dict[str, Any]) -> str:
        """Render HTML report"""
        # Simple markdown to HTML conversion
        md_content = self._render_markdown(data)
        try:
            import markdown
            return markdown.markdown(md_content, extensions=["tables", "fenced_code"])
        except ImportError:
            logger.warning("markdown library not available, returning raw md")
            return md_content

    def _render_pdf(self, asof: date, content: str) -> Optional[str]:
        """Render PDF report"""
        try:
            from weasyprint import HTML, CSS

            html_content = content if "<html" in content.lower() else self._render_html({"data": {}})

            pdf_path = self.output_dir / f"daily_report_{asof}.pdf"
            HTML(string=html_content).write_pdf(pdf_path)

            return str(pdf_path)
        except ImportError:
            logger.warning("weasyprint not available, skipping PDF generation")
            return None
        except Exception as e:
            logger.error(f"PDF generation failed: {e}")
            return None

    def _save_report(self, asof: date, format: str, content: str) -> str:
        """Save report to file"""
        filename = f"daily_report_{asof}.{format}"
        path = self.output_dir / filename

        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"Saved report to {path}")
        return str(path)

    def _save_artifact(self, asof: date, paths: Dict[str, Any]):
        """Save report artifact to database"""
        try:
            from sqlalchemy import text

            query = text("""
                INSERT INTO report_artifacts
                (report_type, date_from, date_to, md_path, html_path, pdf_path, assets_json, status, created_at)
                VALUES (:type, :from, :to, :md, :html, :pdf, :assets, :status, NOW())
            """)

            self.db.execute(query, {
                "type": "daily",
                "from": asof,
                "to": asof,
                "md": paths.get("md_path"),
                "html": paths.get("html_path"),
                "pdf": paths.get("pdf_path"),
                "assets": str(paths.get("charts", [])),
                "status": "completed",
            })
            self.db.commit()

        except Exception as e:
            logger.error(f"Failed to save artifact: {e}")
            self.db.rollback()

    # Custom Jinja2 filters
    @staticmethod
    def _format_pct(value: Optional[float], decimals: int = 2) -> str:
        """Format percentage"""
        if value is None:
            return "N/A"
        return f"{value * 100:.{decimals}f}%"

    @staticmethod
    def _format_usd(value: Optional[float], decimals: int = 2) -> str:
        """Format USD value"""
        if value is None:
            return "N/A"

        if value >= 1e12:
            return f"${value / 1e12:.{decimals}f}T"
        elif value >= 1e9:
            return f"${value / 1e9:.{decimals}f}B"
        elif value >= 1e6:
            return f"${value / 1e6:.{decimals}f}M"
        elif value >= 1e3:
            return f"${value / 1e3:.{decimals}f}K"
        else:
            return f"${value:.{decimals}f}"

    @staticmethod
    def _format_number(value: Optional[float], decimals: int = 2) -> str:
        """Format generic number"""
        if value is None:
            return "N/A"
        return f"{value:,.{decimals}f}"
