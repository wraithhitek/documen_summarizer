"""Core Bedrock service for content summarization."""

import boto3
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Union
from botocore.exceptions import (
    ClientError,
    NoCredentialsError,
    PartialCredentialsError,
    EndpointConnectionError,
    ConnectionError as BotocoreConnectionError
)

from .config import Config
from .validator import ContentValidator, InvalidContentError


class BedrockServiceError(Exception):
    """Raised when Bedrock service encounters an error."""
    pass


class AuthenticationError(Exception):
    """Raised when AWS authentication fails."""
    pass


class ResponseParseError(Exception):
    """Raised when Bedrock response cannot be parsed."""
    pass


class RateLimitError(BedrockServiceError):
    """Raised when API rate limits are exceeded."""
    pass


class ModelNotAvailableError(BedrockServiceError):
    """Raised when the requested model is not available."""
    pass


class InvalidRequestError(BedrockServiceError):
    """Raised when the API request is invalid."""
    pass


class NetworkError(BedrockServiceError):
    """Raised when network connectivity issues occur."""
    pass


class FileReadError(Exception):
    """Raised when a file cannot be read."""
    pass


@dataclass
class SummaryResult:
    """Result of a summarization operation.
    
    Attributes:
        summary: The generated summary text
        original_length: Length of the original content in characters
        summary_length: Length of the summary in characters
        model_used: The Bedrock model ID that was used
        timestamp: When the summary was generated
    """
    summary: str
    original_length: int
    summary_length: int
    model_used: str
    timestamp: datetime


class BedrockSummarizer:
    """Service for summarizing content using Amazon Bedrock.
    
    This class handles all interactions with the Amazon Bedrock API,
    including request building, API invocation, and response parsing.
    """
    
    def __init__(self, config: Config):
        """Initialize the Bedrock summarizer.
        
        Args:
            config: Configuration object with AWS and model settings
            
        Raises:
            AuthenticationError: If AWS credentials are missing or invalid
            BedrockServiceError: If Bedrock client initialization fails
        """
        self.config = config
        self.validator = ContentValidator()
        
        try:
            # Initialize boto3 bedrock-runtime client
            self.client = boto3.client(
                'bedrock-runtime',
                region_name=config.aws_region
            )
            
            # Test credentials by attempting to get caller identity
            # This helps fail fast if credentials are invalid
            sts_client = boto3.client('sts', region_name=config.aws_region)
            sts_client.get_caller_identity()
            
        except NoCredentialsError:
            raise AuthenticationError(
                "AWS credentials not found. Please configure AWS credentials "
                "via environment variables, AWS credentials file, or IAM role."
            )
        except PartialCredentialsError:
            raise AuthenticationError(
                "Incomplete AWS credentials. Please ensure both "
                "AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY are set."
            )
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            if error_code in ['InvalidClientTokenId', 'SignatureDoesNotMatch', 'AccessDenied']:
                raise AuthenticationError(
                    f"AWS authentication failed: {e.response.get('Error', {}).get('Message', str(e))}"
                )
            raise BedrockServiceError(f"Failed to initialize Bedrock client: {str(e)}")
        except EndpointConnectionError:
            raise NetworkError(
                f"Cannot connect to AWS in region '{config.aws_region}'. "
                "Please check your network connection and verify the region configuration is correct."
            )
        except Exception as e:
            raise BedrockServiceError(f"Unexpected error initializing Bedrock client: {str(e)}")
    
    def summarize(self, content: Union[str, Path]) -> SummaryResult:
        """Summarize the provided content using Amazon Bedrock.
        
        This method orchestrates the full summarization flow:
        1. Loads content from file if a Path is provided
        2. Validates input content
        3. Builds the API request
        4. Calls the Bedrock API
        5. Parses the response
        6. Returns a SummaryResult with metadata
        
        Args:
            content: The text content to summarize, or a Path to a file containing the content
            
        Returns:
            SummaryResult containing the summary and metadata
            
        Raises:
            FileReadError: If content is a Path and the file cannot be read
            InvalidContentError: If content is empty or whitespace-only
            BedrockServiceError: If the Bedrock API call fails
            ResponseParseError: If the response cannot be parsed
        """
        # Load content from file if a Path is provided
        if isinstance(content, (Path, str)) and not isinstance(content, str):
            # It's a Path object
            text_content = self._read_file(content)
        elif isinstance(content, str):
            # Check if it looks like a file path (for backward compatibility)
            # We'll treat it as text content directly
            text_content = content
        else:
            text_content = str(content)
        # Step 1: Validate input using ContentValidator
        preprocessed_content = self.validator.preprocess(text_content)
        original_length = len(preprocessed_content)
        
        # Step 2: Build request using _build_request()
        request_body = self._build_request(preprocessed_content)
        
        try:
            # Step 3: Call Bedrock API using invoke_model()
            response = self.client.invoke_model(
                modelId=self.config.model_id,
                body=json.dumps(request_body)
            )
            
            # Read and parse the response body
            response_body = json.loads(response['body'].read())
            
            # Step 4: Parse response using _parse_response()
            summary_text = self._parse_response(response_body)
            
            # Step 5: Create and return SummaryResult with metadata
            result = SummaryResult(
                summary=summary_text,
                original_length=original_length,
                summary_length=len(summary_text),
                model_used=self.config.model_id,
                timestamp=datetime.now()
            )
            
            return result
            
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            error_message = e.response.get('Error', {}).get('Message', str(e))
            
            # Handle specific Bedrock API errors with specific exception types
            if error_code == 'ThrottlingException':
                raise RateLimitError(
                    "Rate limit exceeded. You have made too many requests in a short period. "
                    "Please wait a few moments and try again."
                )
            elif error_code == 'ModelNotReadyException':
                raise ModelNotAvailableError(
                    f"The model '{self.config.model_id}' is currently not ready or unavailable. "
                    "This may be temporary. Please try again in a few moments."
                )
            elif error_code == 'ValidationException':
                raise InvalidRequestError(
                    f"The request to Bedrock was invalid: {error_message}. "
                    "Please check your input content and configuration parameters."
                )
            elif error_code == 'ResourceNotFoundException':
                raise ModelNotAvailableError(
                    f"The model '{self.config.model_id}' was not found. "
                    "Please verify the model ID is correct and available in your AWS region."
                )
            elif error_code == 'AccessDeniedException':
                raise AuthenticationError(
                    f"Access denied to Bedrock service or model '{self.config.model_id}'. "
                    "Please check your AWS permissions and ensure you have access to Amazon Bedrock."
                )
            elif error_code == 'ServiceUnavailableException':
                raise BedrockServiceError(
                    "Amazon Bedrock service is temporarily unavailable. "
                    "Please try again in a few moments."
                )
            elif error_code == 'ModelTimeoutException':
                raise BedrockServiceError(
                    f"The model '{self.config.model_id}' timed out while processing your request. "
                    "Please try again or consider reducing the content length."
                )
            elif error_code == 'ModelErrorException':
                raise BedrockServiceError(
                    f"The model '{self.config.model_id}' encountered an error while processing. "
                    "Please try again or contact support if the issue persists."
                )
            else:
                raise BedrockServiceError(
                    f"Bedrock API error ({error_code}): {error_message}"
                )
                
        except EndpointConnectionError as e:
            raise NetworkError(
                f"Cannot connect to Amazon Bedrock service in region '{self.config.aws_region}'. "
                "Please check your internet connection and verify the AWS region is correct."
            )
        except BotocoreConnectionError as e:
            raise NetworkError(
                f"Network connection error while communicating with Bedrock: {str(e)}. "
                "Please check your internet connection and try again."
            )
        except json.JSONDecodeError as e:
            raise ResponseParseError(
                f"Failed to decode JSON response from Bedrock: {str(e)}. "
                "The service may have returned an unexpected response format."
            )
        except KeyError as e:
            raise ResponseParseError(
                f"Response missing expected field: {str(e)}. "
                "The Bedrock API response structure may have changed."
            )
        except ResponseParseError:
            # Re-raise ResponseParseError as-is
            raise
        except InvalidContentError:
            # Re-raise InvalidContentError as-is
            raise
        except Exception as e:
            # Catch any other unexpected errors
            raise BedrockServiceError(
                f"Unexpected error during summarization: {type(e).__name__}: {str(e)}"
            )
    
    def _read_file(self, file_path: Path) -> str:
        """Read content from a file with UTF-8 encoding.
        
        Args:
            file_path: Path to the file to read
            
        Returns:
            The file content as a string
            
        Raises:
            FileReadError: If the file cannot be read (not found, permission denied, etc.)
        """
        try:
            # Convert to Path object if it's a string
            if isinstance(file_path, str):
                file_path = Path(file_path)
            
            # Read file with UTF-8 encoding
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return content
            
        except FileNotFoundError:
            raise FileReadError(
                f"File not found: {file_path}. Please check the file path and try again."
            )
        except PermissionError:
            raise FileReadError(
                f"Permission denied when reading file: {file_path}. "
                "Please check file permissions."
            )
        except UnicodeDecodeError as e:
            raise FileReadError(
                f"Failed to decode file {file_path} as UTF-8: {str(e)}. "
                "Please ensure the file is encoded in UTF-8."
            )
        except IsADirectoryError:
            raise FileReadError(
                f"Path is a directory, not a file: {file_path}. "
                "Please provide a path to a file."
            )
        except OSError as e:
            raise FileReadError(
                f"Error reading file {file_path}: {str(e)}"
            )
        except Exception as e:
            raise FileReadError(
                f"Unexpected error reading file {file_path}: {type(e).__name__}: {str(e)}"
            )
    
    def summarize_file(self, file_path: Union[str, Path]) -> SummaryResult:
        """Summarize content from a file.
        
        This is a convenience method that reads a file and summarizes its content.
        It produces the same results as calling summarize() with the file content directly.
        
        Args:
            file_path: Path to the file containing content to summarize
            
        Returns:
            SummaryResult containing the summary and metadata
            
        Raises:
            FileReadError: If the file cannot be read
            InvalidContentError: If file content is empty or whitespace-only
            BedrockServiceError: If the Bedrock API call fails
            ResponseParseError: If the response cannot be parsed
        """
        # Convert to Path object
        if isinstance(file_path, str):
            file_path = Path(file_path)
        
        # Read file content
        content = self._read_file(file_path)
        
        # Use the regular summarize method
        return self.summarize(content)
    
    def _build_request(self, content: str) -> dict:
        """Build a Bedrock API request for content summarization.
        
        Args:
            content: The content to summarize
            
        Returns:
            Dictionary containing the formatted API request
        """
        # Format request according to Claude message API format
        request = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "messages": [
                {
                    "role": "user",
                    "content": f"Summarize the following text:\n\n{content}"
                }
            ]
        }
        
        return request
    
    def _parse_response(self, response: dict) -> str:
        """Parse a Bedrock API response to extract the summary text.
        
        Args:
            response: The response dictionary from Bedrock API
            
        Returns:
            The extracted summary text
            
        Raises:
            ResponseParseError: If the response structure is malformed or missing expected fields
        """
        try:
            # Check if response has the expected structure
            if not isinstance(response, dict):
                raise ResponseParseError(
                    f"Expected response to be a dictionary, got {type(response).__name__}"
                )
            
            # Extract content array from response
            if 'content' not in response:
                raise ResponseParseError(
                    "Response missing 'content' field. "
                    f"Available fields: {list(response.keys())}"
                )
            
            content_array = response['content']
            
            # Validate content array
            if not isinstance(content_array, list):
                raise ResponseParseError(
                    f"Expected 'content' to be a list, got {type(content_array).__name__}"
                )
            
            if len(content_array) == 0:
                raise ResponseParseError(
                    "Response 'content' array is empty"
                )
            
            # Extract text from first content item
            first_content = content_array[0]
            
            if not isinstance(first_content, dict):
                raise ResponseParseError(
                    f"Expected content item to be a dictionary, got {type(first_content).__name__}"
                )
            
            if 'text' not in first_content:
                raise ResponseParseError(
                    f"Content item missing 'text' field. "
                    f"Available fields: {list(first_content.keys())}"
                )
            
            summary_text = first_content['text']
            
            # Validate that text is a string
            if not isinstance(summary_text, str):
                raise ResponseParseError(
                    f"Expected 'text' to be a string, got {type(summary_text).__name__}"
                )
            
            return summary_text
            
        except ResponseParseError:
            # Re-raise ResponseParseError as-is
            raise
        except Exception as e:
            # Wrap any unexpected errors
            raise ResponseParseError(
                f"Unexpected error parsing response: {str(e)}"
            )
