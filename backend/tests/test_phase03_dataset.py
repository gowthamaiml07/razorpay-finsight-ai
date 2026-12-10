import sqlalchemy as sa
from sqlalchemy import func, select

from app.core.enums import DataSource, RefundStatus
from app.models import DatasetAnomalyScenario, Refund, Settlement, Transaction
from app.services.data_generation.config import MerchantSpec
from app.services.data_generation.generator import DatasetGenerator


def small_spec() -> tuple[MerchantSpec, ...]:
    return (
        MerchantSpec(
            id="merchant_test_generated",
            name="Test Generated Merchant",
            slug="test-generated",
            merchant_code="TST-00001",
            business_name="Test Generated Merchant Private Limited",
            business_category="Testing",
            email="test@example.local",
            transaction_count=60,
            settlement_count=5,
            refund_count=3,
            invoice_count=4,
            adjustment_count=2,
            anomaly_count=2,
            alert_count=3,
            document_count=1,
        ),
    )


def build_generator(db, tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.data_generation.generator.ROOT", tmp_path)
    generator = DatasetGenerator(
        db,
        seed=4242,
        run_key="pytest-dataset",
        merchant_specs=small_spec(),
    )
    monkeypatch.setattr(db, "commit", lambda: db.flush())
    return generator


def test_generation_is_deterministic_and_financially_consistent(
    test_session_factory, tmp_path, monkeypatch
) -> None:
    db = test_session_factory()
    try:
        first = build_generator(db, tmp_path, monkeypatch).generate()
        first_counts = dict(first["counts"])
        first_settlement_mismatches = int(
            db.scalar(
                select(func.count())
                .select_from(Settlement)
                .where(
                    Settlement.expected_payout_paise
                    != Settlement.gross_amount_paise
                    - Settlement.refund_amount_paise
                    - Settlement.fee_amount_paise
                    - Settlement.gst_amount_paise
                    + Settlement.adjustment_amount_paise
                )
            )
            or 0
        )
        wrong_source = int(
            db.scalar(
                select(func.count())
                .select_from(Transaction)
                .where(Transaction.id.like("gen-%"), Transaction.data_source != DataSource.SYNTHETIC)
            )
            or 0
        )
        db.rollback()

        second = build_generator(db, tmp_path, monkeypatch).generate()
        assert dict(second["counts"]) == first_counts
        assert first_settlement_mismatches == 0
        assert wrong_source == 0
        assert first_counts["transactions"] >= 60
        assert first_counts["settlements"] >= 5
        assert first_counts["refunds"] >= 3
        assert first_counts["invoices"] >= 4
        assert first_counts["dataset_anomaly_scenarios"] >= 2
        assert first_counts["documents"] >= 1
        db.rollback()
    finally:
        db.close()


def test_generated_anomaly_entities_exist(test_session_factory, tmp_path, monkeypatch) -> None:
    db = test_session_factory()
    try:
        build_generator(db, tmp_path, monkeypatch).generate()
        orphan_anomalies = int(
            db.scalar(
                select(func.count())
                .select_from(DatasetAnomalyScenario)
                .where(
                    sa.or_(
                        DatasetAnomalyScenario.entity_id.is_(None),
                        DatasetAnomalyScenario.entity_id == "",
                    )
                )
            )
            or 0
        )
        processed_refunds = int(
            db.scalar(
                select(func.count())
                .select_from(Refund)
                .where(Refund.refund_status == RefundStatus.PROCESSED)
            )
            or 0
        )
        assert orphan_anomalies == 0
        assert processed_refunds > 0
        db.rollback()
    finally:
        db.close()
