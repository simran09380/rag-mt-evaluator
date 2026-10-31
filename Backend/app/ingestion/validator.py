from fastapi import HTTPException


# Translation: reference is optional
TRANSLATION_REQUIRED_COLUMNS = {
    "source",
    "hypothesis",
}

PARAGRAPH_REQUIRED_COLUMNS = {
    "paragraph_id",
    "text",
    "language",
    "domain",
    "source_type",
    "authority",
    "document_id",
}

SECTION_REQUIRED_COLUMNS = {
    "section_id",
    "section_title",
    "text",
    "language",
    "domain",
    "source_type",
    "authority",
    "document_id",
}


def detect_dataset_type(records: list[dict]) -> str:
    """
    Detect the uploaded dataset type.

    Supports:
        - Translation datasets
        - Paragraph datasets
        - Section datasets
    """

    if not records:
        raise HTTPException(
            status_code=400,
            detail="Dataset is empty.",
        )

    columns = set(records[0].keys())

    if TRANSLATION_REQUIRED_COLUMNS.issubset(columns):
        return "translation"

    if PARAGRAPH_REQUIRED_COLUMNS.issubset(columns):
        return "paragraph"

    if SECTION_REQUIRED_COLUMNS.issubset(columns):
        return "section"

    raise HTTPException(
        status_code=400,
        detail=(
            "Unsupported dataset structure. "
            "Translation datasets require source and hypothesis. "
            "Reference is optional. "
            "Paragraph datasets require paragraph_id, text, "
            "language, domain, source_type, authority, document_id. "
            "Section datasets require section_id, section_title, "
            "text, language, domain, source_type, authority, "
            "document_id."
        ),
    )


def validate_dataset(records: list[dict]) -> list[dict]:
    """Validate the uploaded dataset."""

    dataset_type = detect_dataset_type(records)

    if dataset_type == "translation":
        return validate_translation_dataset(records)

    if dataset_type == "paragraph":
        return validate_paragraph_dataset(records)

    if dataset_type == "section":
        return validate_section_dataset(records)

    return records


def validate_translation_dataset(
    records: list[dict],
) -> list[dict]:
    """
    Validate translation datasets.

    Required:
        - source
        - hypothesis

    Optional:
        - reference
        - id
        - source_lang
        - target_lang
    """

    seen_ids = set()
    seen_pairs = set()

    for index, record in enumerate(records, start=1):

        # Check required columns in every row
        missing = TRANSLATION_REQUIRED_COLUMNS - record.keys()

        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Row {index}: Missing columns {missing}",
            )

        # Validate source and hypothesis
        for column in TRANSLATION_REQUIRED_COLUMNS:
            value = record.get(column)

            if value is None or str(value).strip() == "":
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Row {index}: "
                        f"'{column}' cannot be empty."
                    ),
                )

            record[column] = str(value).strip()

        # Reference is optional
        reference = record.get("reference")

        if reference is None or str(reference).strip() == "":
            record["reference"] = None
        else:
            record["reference"] = str(reference).strip()

        # Language codes are optional
        for column in ("source_lang", "target_lang"):
            value = record.get(column)

            if value is None or str(value).strip() == "":
                record[column] = None
            else:
                record[column] = str(value).strip().lower()

        # Check duplicate IDs only when an ID is provided
        record_id = record.get("id")

        if record_id is not None and str(record_id).strip() != "":
            record_id = str(record_id).strip()

            if record_id in seen_ids:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Row {index}: "
                        f"Duplicate ID '{record_id}'."
                    ),
                )

            seen_ids.add(record_id)

        # Check duplicate translation pairs
        pair = (
            record["source"],
            record["hypothesis"],
        )

        if pair in seen_pairs:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Row {index}: "
                    "Duplicate translation pair found."
                ),
            )

        seen_pairs.add(pair)

    return records


def validate_paragraph_dataset(
    records: list[dict],
) -> list[dict]:

    seen_ids = set()

    for index, record in enumerate(records, start=1):

        missing = PARAGRAPH_REQUIRED_COLUMNS - record.keys()

        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Row {index}: Missing columns {missing}",
            )

        for column in PARAGRAPH_REQUIRED_COLUMNS:
            value = record.get(column)

            if value is None or str(value).strip() == "":
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Row {index}: "
                        f"'{column}' cannot be empty."
                    ),
                )

        paragraph_id = str(record["paragraph_id"]).strip()

        if paragraph_id in seen_ids:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Row {index}: Duplicate paragraph_id "
                    f"'{paragraph_id}'."
                ),
            )

        seen_ids.add(paragraph_id)

    return records


def validate_section_dataset(
    records: list[dict],
) -> list[dict]:

    seen_ids = set()

    for index, record in enumerate(records, start=1):

        missing = SECTION_REQUIRED_COLUMNS - record.keys()

        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Row {index}: Missing columns {missing}",
            )

        for column in SECTION_REQUIRED_COLUMNS:
            value = record.get(column)

            if value is None or str(value).strip() == "":
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Row {index}: "
                        f"'{column}' cannot be empty."
                    ),
                )

        section_id = str(record["section_id"]).strip()

        if section_id in seen_ids:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Row {index}: Duplicate section_id "
                    f"'{section_id}'."
                ),
            )

        seen_ids.add(section_id)

    return records