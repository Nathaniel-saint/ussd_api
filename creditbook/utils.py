import re
from decimal import Decimal

def normalize_phone_number(raw_phone: str) -> str:
    """
    Standardize Ghanaian phone numbers into E.164 format (+233XXXXXXXXX).
    Examples:
      '0542898745' -> '+233542898745'
      '542898745'  -> '+233542898745'
      '233542898745' -> '+233542898745'
      '+233-542-898-745' -> '+233542898745'
    """
    if not raw_phone:
        return ""
    
    # Strip spaces, dashes, parentheses
    cleaned = re.sub(r'[\s\-\(\)]', '', str(raw_phone).strip())
    
    if cleaned.startswith('+233'):
        return cleaned
    if cleaned.startswith('233') and len(cleaned) == 12:
        return f"+{cleaned}"
    if cleaned.startswith('0') and len(cleaned) == 10:
        return f"+233{cleaned[1:]}"
    if len(cleaned) == 9 and not cleaned.startswith('0'):
        return f"+233{cleaned}"
    
    # If it's already an international format or standard format
    if not cleaned.startswith('+') and cleaned.isdigit():
        return f"+{cleaned}"
        
    return cleaned

def format_currency(amount) -> str:
    """Format decimal/float into GHS format, e.g. GHS 50.00"""
    try:
        dec = Decimal(str(amount))
        return f"GHS {dec:.2f}"
    except Exception:
        return f"GHS {amount}"

