import argparse

import pandas as pd


T_ZERO = pd.Timestamp("2025-01-01 00:00:00")

MONTH_NAMES = {
    1: "Januari",
    2: "Februari",
    3: "Maret",
    4: "April",
    5: "Mei",
    6: "Juni",
    7: "Juli",
    8: "Agustus",
    9: "September",
    10: "Oktober",
    11: "November",
    12: "Desember",
}


def parse_month_number(value: str) -> int:
    try:
        month = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Bulan harus berupa angka 1-12, bukan: {value}"
        ) from exc

    if not 1 <= month <= 12:
        raise argparse.ArgumentTypeError(
            f"Bulan harus berada dalam rentang 1-12, bukan: {value}"
        )

    return month


def is_month_in_range(month: int, from_month: int, to_month: int) -> bool:
    if from_month <= to_month:
        return from_month <= month <= to_month
    return month >= from_month or month <= to_month


def dominant_month(group: pd.DataFrame) -> int:
    month_counts = group["operation_month"].value_counts()
    max_count = month_counts.max()
    candidate_months = set(month_counts[month_counts == max_count].index)

    for month in group.sort_values("arrival_time")["operation_month"]:
        if month in candidate_months:
            return int(month)

    raise ValueError("Tidak dapat menentukan bulan dominan voyage.")


def slice_data_by_dominant_month(
    data_path: str = "data/processed/jssp_data.csv",
    target_path: str = "data/processed/job_target_time.csv",
    from_bulan: int = 1,
    to_bulan: int = 12,
    out_data_path: str = "data/processed/jssp_data_sliced.csv",
    out_target_path: str = "data/processed/job_target_time_sliced.csv",
):
    df = pd.read_csv(data_path)
    df_target = pd.read_csv(target_path)

    required_columns = {"job_id", "voyage", "arrival_time"}
    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        raise ValueError(f"Kolom wajib tidak ditemukan di data operasi: {sorted(missing_columns)}")

    df = df.copy()
    df["operation_datetime"] = T_ZERO + pd.to_timedelta(df["arrival_time"], unit="h")
    df["operation_month"] = df["operation_datetime"].dt.month

    voyage_month = (
        df.groupby(["job_id", "voyage"], as_index=False)
        .apply(lambda group: pd.Series({"dominant_month": dominant_month(group)}), include_groups=False)
        .reset_index(drop=True)
    )
    selected_pairs = voyage_month[
        voyage_month["dominant_month"].map(
            lambda month: is_month_in_range(int(month), from_bulan, to_bulan)
        )
    ][["job_id", "voyage", "dominant_month"]]

    if selected_pairs.empty:
        raise ValueError(
            "Tidak ada voyage dengan bulan dominan pada rentang "
            f"{MONTH_NAMES[from_bulan]} sampai {MONTH_NAMES[to_bulan]}."
        )

    selected_original_pairs = selected_pairs[["job_id", "voyage"]].drop_duplicates()
    sliced_df = df.merge(selected_original_pairs, on=["job_id", "voyage"], how="inner").copy()

    original_jobs = sliced_df["job_id"].drop_duplicates().tolist()
    remap_dict = {old: new for new, old in enumerate(original_jobs)}
    sliced_df["job_id"] = sliced_df["job_id"].map(remap_dict)

    sliced_df = sliced_df.sort_values(by=["job_id", "voyage", "arrival_time"]).reset_index(drop=True)
    sliced_df["op_seq"] = sliced_df.groupby(["job_id", "voyage"]).cumcount()

    sliced_df = sliced_df.drop(columns=["operation_datetime", "operation_month"])

    target_pairs = set(df_target[["job_id", "voyage"]].itertuples(index=False, name=None))
    selected_pair_set = set(selected_original_pairs.itertuples(index=False, name=None))
    missing_targets = selected_pair_set - target_pairs
    if missing_targets:
        missing_preview = sorted(missing_targets)[:5]
        raise ValueError(f"Ada voyage terpilih tanpa target target_time: {missing_preview}")

    target_lookup = selected_original_pairs.copy()
    target_lookup["mapped_job_id"] = target_lookup["job_id"].map(remap_dict)

    sliced_target = df_target.merge(
        target_lookup,
        on=["job_id", "voyage"],
        how="inner",
    ).copy()
    sliced_target["job_id"] = sliced_target["mapped_job_id"]
    sliced_target = sliced_target.drop(columns=["mapped_job_id"])
    sliced_target = sliced_target.sort_values(by=["job_id", "voyage"]).reset_index(drop=True)

    sliced_df.to_csv(out_data_path, index=False)
    sliced_target.to_csv(out_target_path, index=False)

    print(
        "Slicing bulan dominan voyage | "
        f"Rentang: {MONTH_NAMES[from_bulan]}-{MONTH_NAMES[to_bulan]} | "
        f"Jobs: {len(original_jobs)} | Voyages: {len(selected_original_pairs)} | "
        f"Operations: {len(sliced_df)}"
    )
    print(f"Output data   : {out_data_path}")
    print(f"Output target : {out_target_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=(
            "Slice data JSSP berdasarkan bulan dominan voyage, lalu sertakan "
            "seluruh operasi lengkap dari setiap voyage terpilih."
        )
    )
    parser.add_argument(
        "--from-bulan",
        required=True,
        type=parse_month_number,
        help="Bulan awal rentang slicing dalam angka 1-12.",
    )
    parser.add_argument(
        "--to_bulan",
        "--to-bulan",
        dest="to_bulan",
        required=True,
        type=parse_month_number,
        help="Bulan akhir rentang slicing dalam angka 1-12.",
    )
    parser.add_argument(
        "--data-path",
        default="data/processed/jssp_data.csv",
        help="Path input data operasi penuh.",
    )
    parser.add_argument(
        "--target-path",
        default="data/processed/job_target_time.csv",
        help="Path input target waktu voyage penuh.",
    )
    parser.add_argument(
        "--out-data-path",
        default="data/processed/jssp_data_sliced.csv",
        help="Path output data operasi hasil slicing.",
    )
    parser.add_argument(
        "--out-target-path",
        default="data/processed/job_target_time_sliced.csv",
        help="Path output target waktu hasil slicing.",
    )

    args = parser.parse_args()
    slice_data_by_dominant_month(
        data_path=args.data_path,
        target_path=args.target_path,
        from_bulan=args.from_bulan,
        to_bulan=args.to_bulan,
        out_data_path=args.out_data_path,
        out_target_path=args.out_target_path,
    )
