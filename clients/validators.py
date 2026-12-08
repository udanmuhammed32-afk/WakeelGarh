from django.core.validators import RegexValidator

# Accepts common Pakistani formats such as 0300-1234567, 03001234567,
# +92 300 1234567 and landlines like (042) 35761234.
phone_validator = RegexValidator(
    regex=r"^\+?[0-9(][0-9 ()\-]{6,18}[0-9]$",
    message="Enter a valid phone number, e.g. 0300-1234567 or +92 300 1234567.",
)
