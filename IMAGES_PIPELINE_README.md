# Card Images Pipeline

The `CardImagesPipeline` automatically downloads card images from Scryfall and uploads them to AWS S3, adding `front_url` and `back_url` fields to card data.

## Features

- **Automatic Image Processing**: Downloads PNG images from Scryfall
- **S3 Upload**: Uploads images to your AWS S3 bucket
- **Dual Face Support**: Handles both single-face and two-face cards
- **URL Injection**: Adds `front_url` and `back_url` to card JSON data
- **Error Handling**: Continues processing even if some images fail

## Setup

### 1. Create `.env` File

Create a `.env` file in the project root with your AWS credentials:

```env
AWS_BUCKET_NAME=your-bucket-name
AWS_ACCESS_KEY_ID=your-access-key-id
AWS_SECRET_ACCESS_KEY=your-secret-access-key
AWS_REGION_NAME=us-east-1
```

### 2. AWS S3 Bucket

Ensure your S3 bucket exists and your AWS credentials have:
- `s3:PutObject` permission
- `s3:PutObjectAcl` permission (if needed)

## How It Works

### Single Face Cards
- Downloads PNG from `image_uris.png`
- Uploads to S3: `new/{set_name}/{card_id}_front.png`
- Adds `front_url` to card data

### Two Face Cards
- Downloads front PNG from `card_faces[0].image_uris.png`
- Downloads back PNG from `card_faces[1].image_uris.png`
- Uploads to S3:
  - `new/{set_name}/{card_id}_front.png`
  - `new/{set_name}/{card_id}_back.png`
- Adds `front_url` and `back_url` to card data

## S3 Path Format

Images are stored with the following path structure:
```
bucket-name/
  new/
    {set_name}/
      {card_id}_front.png
      {card_id}_back.png  (for two-face cards only)
```

Example:
- `my-bucket/new/tmt/c4d24ff3-315d-44cd-8c27-d8ad6972e027_front.png`
- `my-bucket/new/afin/9b74f022-3e1d-481d-b822-cd86060a9901_front.png`
- `my-bucket/new/afin/9b74f022-3e1d-481d-b822-cd86060a9901_back.png`

## Pipeline Order

The images pipeline runs **before** the CardSetPipeline (priority 200 vs 300), so:
1. Images are downloaded and uploaded to S3
2. `front_url` and `back_url` are added to card data
3. Card data (with URLs) is saved to JSON files

## Output

After processing, card JSON will include:

**Single Face Card:**
```json
{
  "id": "c4d24ff3-315d-44cd-8c27-d8ad6972e027",
  "name": "Dark Ritual",
  "set": "2ed",
  "front_url": "https://your-bucket.s3.us-east-1.amazonaws.com/new/2ed/c4d24ff3-315d-44cd-8c27-d8ad6972e027_front.png",
  ...
}
```

**Two Face Card:**
```json
{
  "id": "9b74f022-3e1d-481d-b822-cd86060a9901",
  "name": "Delivery Moogle // Delivery Moogle",
  "set": "afin",
  "card_faces": [...],
  "front_url": "https://your-bucket.s3.us-east-1.amazonaws.com/new/afin/9b74f022-3e1d-481d-b822-cd86060a9901_front.png",
  "back_url": "https://your-bucket.s3.us-east-1.amazonaws.com/new/afin/9b74f022-3e1d-481d-b822-cd86060a9901_back.png",
  ...
}
```

## Statistics

The pipeline logs statistics at the end:
- Total images uploaded
- Total images failed

## Error Handling

- If image download fails: Card data is saved without image URLs
- If S3 upload fails: Error is logged, card data is saved without image URLs
- Pipeline continues processing other cards even if some fail

## Disabling the Images Pipeline

To disable image processing, comment out the pipeline in `scryfall/settings.py`:

```python
ITEM_PIPELINES = {
    # "scryfall.pipelines.CardImagesPipeline": 200,  # Disabled
    "scryfall.pipelines.CardSetPipeline": 300,
}
```

## Requirements

- `boto3` - AWS SDK (already installed)
- `python-dotenv` - For loading .env file (already installed)
- `requests` - For downloading images (already installed)

