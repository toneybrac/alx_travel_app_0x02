from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string

@shared_task
def send_payment_confirmation_email(user_email, booking_ref, amount):
    """
    Send payment confirmation email
    """
    subject = 'Payment Confirmation - ALX Travel App'
    html_message = render_to_string('emails/payment_confirmation.html', {
        'booking_ref': booking_ref,
        'amount': amount,
        'user_email': user_email
    })
    
    plain_message = f"""
    Dear Customer,
    
    Your payment has been confirmed successfully!
    
    Booking Reference: {booking_ref}
    Amount: {amount} ETB
    
    Thank you for choosing ALX Travel App.
    
    Best regards,
    ALX Travel Team
    """
    
    send_mail(
        subject=subject,
        message=plain_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user_email],
        html_message=html_message,
        fail_silently=False,
    )
    return f"Confirmation email sent to {user_email}"
