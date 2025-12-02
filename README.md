# Content Summarizer

A Python application that leverages Amazon Bedrock's AI capabilities to generate concise summaries of long-form content such as articles and blog posts.

## Features

- Summarize articles and blog posts using AWS Bedrock's Claude models
- Support for both direct text input and file input
- Configurable summarization parameters (model, max tokens, temperature)
- Comprehensive error handling with user-friendly messages
- Input validation to ensure quality content processing
- Detailed metadata in results (original length, summary length, model used)

## Prerequisites

- Python 3.8 or higher
- AWS Account with Amazon Bedrock access
- AWS credentials configured (access key and secret key)
- Amazon Bedrock model access enabled (Claude 3 Haiku recommended)

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd content-summarizer
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
```bash
cp .env.example .env
```

4. Edit `.env` file with your AWS credentials and preferences:
```
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_access_key_here
AWS_SECRET_ACCESS_KEY=your_secret_key_here
BEDROCK_MODEL_ID=anthropic.claude-3-haiku-20240307-v1:0
MAX_TOKENS=1024
TEMPERATURE=0.5
```

## Required Environment Variables

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `AWS_REGION` | AWS region for Bedrock service | us-east-1 | Yes |
| `AWS_ACCESS_KEY_ID` | Your AWS access key | - | Yes |
| `AWS_SECRET_ACCESS_KEY` | Your AWS secret key | - | Yes |
| `BEDROCK_MODEL_ID` | Bedrock model to use | anthropic.claude-3-haiku-20240307-v1:0 | No |
| `MAX_TOKENS` | Maximum tokens in summary | 1024 | No |
| `TEMPERATURE` | Model temperature (0-1) | 0.5 | No |

## Usage

### Summarize text directly:

```bash
python main.py --text "Your long article text here..."
```

### Summarize from a file:

```bash
python main.py --file example_article.txt
```

### Example with the included sample article:

```bash
python main.py --file example_article.txt
```

Expected output:
```
Summary:
--------
Artificial intelligence is revolutionizing healthcare through medical imaging analysis, 
natural language processing of clinical records, and accelerated drug discovery. While 
these advances offer significant benefits, they also raise important ethical concerns 
around data privacy, algorithmic bias, and human judgment that require careful 
consideration by healthcare providers, technologists, and policymakers.

Metadata:
---------
Original Length: 1,234 characters
Summary Length: 287 characters
Model Used: anthropic.claude-3-haiku-20240307-v1:0
Timestamp: 2025-11-27 10:30:45
```

## Error Messages and Troubleshooting

### Common Errors

**"Content cannot be empty or contain only whitespace"**
- Cause: Input text is empty or contains only spaces/tabs/newlines
- Solution: Provide valid text content with actual characters

**"AWS credentials not found"**
- Cause: Missing or invalid AWS credentials in environment variables
- Solution: Ensure `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` are set correctly in `.env`

**"Rate limit exceeded"**
- Cause: Too many requests to Amazon Bedrock API
- Solution: Wait a few moments and retry. Consider implementing delays between requests

**"Model not ready or unavailable"**
- Cause: The specified Bedrock model is not available in your region or account
- Solution: Check that you have enabled model access in AWS Bedrock console, or try a different model

**"Invalid model parameters"**
- Cause: Configuration values are outside valid ranges
- Solution: Ensure `MAX_TOKENS` is positive and `TEMPERATURE` is between 0 and 1

**"Connection error"**
- Cause: Network connectivity issues with AWS
- Solution: Check your internet connection and AWS service status

**"File not found"**
- Cause: The specified file path doesn't exist
- Solution: Verify the file path is correct and the file exists

### Enabling Bedrock Model Access

1. Log in to AWS Console
2. Navigate to Amazon Bedrock service
3. Go to "Model access" in the left sidebar
4. Request access to Claude 3 models (Haiku, Sonnet, or Opus)
5. Wait for approval (usually instant for most accounts)

## Testing

Run the test suite:

```bash
# Run all tests
pytest

# Run only unit tests
pytest tests/unit/

# Run only property-based tests
pytest tests/property/

# Run with coverage report
pytest --cov=src --cov-report=html
```

## Project Structure

```
content-summarizer/
├── src/
│   ├── __init__.py
│   ├── config.py          # Configuration management
│   ├── validator.py       # Input validation
│   └── summarizer.py      # Core Bedrock integration
├── tests/
│   ├── unit/              # Unit tests
│   ├── property/          # Property-based tests
│   └── integration/       # Integration tests
├── main.py                # CLI entry point
├── requirements.txt       # Python dependencies
├── .env.example          # Example environment variables
├── example_article.txt   # Sample article for testing
└── README.md             # This file
```

## Available Models

The application supports various Claude models on Amazon Bedrock:

- `anthropic.claude-3-haiku-20240307-v1:0` - Fast and cost-effective (recommended)
- `anthropic.claude-3-sonnet-20240229-v1:0` - Balanced performance and quality
- `anthropic.claude-3-5-sonnet-20240620-v1:0` - Highest quality

Update `BEDROCK_MODEL_ID` in your `.env` file to switch models.

## Configuration Tips

### For shorter summaries:
```
MAX_TOKENS=512
TEMPERATURE=0.3
```

### For more creative summaries:
```
MAX_TOKENS=2048
TEMPERATURE=0.8
```

### For technical/factual content:
```
MAX_TOKENS=1024
TEMPERATURE=0.2
```

## Limitations

- Maximum input content length: 100,000 characters
- API response time: 2-5 seconds per request
- Rate limits apply based on your AWS account tier
- Requires active internet connection
- Costs apply based on AWS Bedrock pricing (input/output tokens)

## License

[Your License Here]

## Contributing

[Your Contributing Guidelines Here]