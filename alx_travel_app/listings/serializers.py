from rest_framework import serializers
from .models import Payment, Booking
from django.conf import settings

class PaymentSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source='booking.booking_reference', read_only=True)
    user_email = serializers.EmailField(source='booking.user.email', read_only=True)
    
    class Meta:
        model = Payment
        fields = [
            'id', 'transaction_id', 'chapa_transaction_id', 'amount',
            'currency', 'status', 'payment_method', 'checkout_url',
            'booking_reference', 'user_email', 'created_at', 'updated_at'
        ]
        read_only_fields = ['status', 'checkout_url', 'chapa_transaction_id']


class PaymentInitiationSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField(required=True)
    return_url = serializers.URLField(default=settings.FRONTEND_URL + '/payment/callback')
    cancel_url = serializers.URLField(default=settings.FRONTEND_URL + '/payment/cancel')
    
    def validate_booking_id(self, value):
        try:
            booking = Booking.objects.get(id=value)
            # Check if booking already has a successful payment
            if hasattr(booking, 'payment') and booking.payment.status == 'successful':
                raise serializers.ValidationError("Payment already completed for this booking")
            return value
        except Booking.DoesNotExist:
            raise serializers.ValidationError("Booking not found")
