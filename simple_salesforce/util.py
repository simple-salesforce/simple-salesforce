"""Utility functions for simple-salesforce"""

import datetime
import xml.dom.minidom
from typing import Any, Iterable, List, Mapping, MutableMapping, NamedTuple, \
    NoReturn, \
    Optional, \
    TypeVar, Union
from urllib.parse import unquote, urljoin, urlsplit

import requests

from .exceptions import (SalesforceExpiredSession, SalesforceGeneralError,
                         SalesforceMalformedRequest,
                         SalesforceMoreThanOneRecord, SalesforceRefusedRequest,
                         SalesforceResourceNotFound)

Headers = MutableMapping[str, str]
Proxies = MutableMapping[str, str]
BulkDataAny = List[Mapping[str, Any]]
BulkDataStr = List[Mapping[str, str]]
T = TypeVar('T')

class Usage(NamedTuple):
    """Usage information for a Salesforce org"""
    used: int
    total: int

class PerAppUsage(NamedTuple):
    """Per App Usage information for a Salesforce org"""
    used: int
    total: int
    name: str

# pylint: disable=invalid-name
def getUniqueElementValueFromXmlString(
        xmlString: Union[str, bytes],
        elementName: str) -> Optional[str]:
    """
    Extracts an element value from an XML string.

    For example, invoking
    getUniqueElementValueFromXmlString(
        '<?xml version="1.0" encoding="UTF-8"?><foo>bar</foo>', 'foo')
    should return the value 'bar'.
    """
    xmlStringAsDom = xml.dom.minidom.parseString(xmlString)
    elementsByName = xmlStringAsDom.getElementsByTagName(elementName)
    elementValue = None
    if len(elementsByName) > 0:
        elementValue = (
            elementsByName[0]
            .toxml()
            .replace('<' + elementName + '>', '')
            .replace('</' + elementName + '>', '')
        )
    return elementValue


# Characters a server may ignore at either end of a path segment before it
# resolves "." and "..": the ASCII controls and space, plus DEL.
_SEGMENT_PADDING = ''.join(map(chr, range(0x21))) + '\x7f'


def _is_dot_segment(segment: str) -> bool:
    """Check for a dot segment after stripping path parameters and padding."""
    return segment.split(';', 1)[0].strip(_SEGMENT_PADDING) in ('.', '..')


def safe_urljoin(base: str, path: str) -> str:
    """Join ``path`` onto ``base``, refusing any result outside ``base``.

    ``urljoin`` discards ``base`` when ``path`` is an absolute URL or a
    network-path reference (``//host``), and resolves ``..`` segments. A
    caller-supplied record Id could otherwise send an authenticated request,
    including its bearer token, to an arbitrary host.

    Salesforce can resolve dot segments after decoding slashes and stripping
    trailing tabs. Decode the path component for validation only, so external
    IDs keep their original encoding.
    """
    url = urljoin(base, path)
    resource_path = unquote(urlsplit(path).path).replace('\\', '/')
    if not url.startswith(base) or any(
            _is_dot_segment(segment) for segment in resource_path.split('/')):
        raise ValueError(f'{path!r} is not a path relative to the Salesforce '
                         f'resource URL')
    return url


def date_to_iso8601(date: datetime.date) -> str:
    """Returns an ISO8601 string from a date"""
    datetimestr = date.strftime('%Y-%m-%dT%H:%M:%S')
    timezonestr = date.strftime('%z')
    if not timezonestr:
        # Naive datetimes carry no UTC offset. Without this, the offset
        # slices below are empty and the result ends with a dangling ':'
        # (e.g. '2014-03-22T00:00:00:'), which Salesforce rejects as a
        # malformed dateTime. Treat naive datetimes as UTC instead.
        timezonestr = '+0000'
    return (
        f'{datetimestr}{timezonestr[0:3]}:{timezonestr[3:5]}'
        .replace(':', '%3A')
        .replace('+', '%2B')
    )


def exception_handler(
        result: requests.Response,
        name: str = "") -> NoReturn:
    """Exception router. Determines which error to raise for bad results"""
    try:
        response_content = result.json()
    # pylint: disable=broad-except
    except Exception:
        response_content = result.text

    exc_map = {
        300: SalesforceMoreThanOneRecord,
        400: SalesforceMalformedRequest,
        401: SalesforceExpiredSession,
        403: SalesforceRefusedRequest,
        404: SalesforceResourceNotFound,
    }
    exc_cls = exc_map.get(result.status_code, SalesforceGeneralError)

    raise exc_cls(result.url, result.status_code, name, response_content)


def call_salesforce(
        url: str,
        method: str,
        session: requests.Session,
        headers: Headers,
        **kwargs: Any) -> requests.Response:
    """Utility method for performing HTTP call to Salesforce.

    Returns a `requests.result` object.
    """

    additional_headers = kwargs.pop('additional_headers', {})
    headers.update(additional_headers or {})
    result = session.request(method, url, headers=headers, **kwargs)

    if result.status_code >= 300:
        exception_handler(result)

    return result

def list_from_generator(
        generator_function: Iterable[Iterable[T]]
) -> List[T]:
    """Utility method for constructing a list from a generator function"""
    ret_val: List[T] = []
    for list_results in generator_function:
        ret_val.extend(list_results)
    return ret_val
