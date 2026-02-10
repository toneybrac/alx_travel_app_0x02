from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from django.shortcuts import get_object_or_404
import requests
import json
import uuid
from datetime import datetime

from .models import Payment, Booking
from .serializers import PaymentSerializer, PaymentInitiationSerializer
from .tasks import send_payment_confirmation_email

class PaymentViewSet(viewsets.ModelViewSet):
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return self.queryset.filter(booking__user=self.request.user)
    
    @action(detail=False, methods=['post'], url_path='initiate')
    def initiate_payment(self, request):
        """
        Initiate payment with Chapa API
        """
        serializer = PaymentInitiationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            booking = Booking.objects.get(id=serializer.validated_data['booking_id'])
            
            # Create payment record
            transaction_id = f"TX-{uuid.uuid4().hex[:10].upper()}"
            payment = Payment.objects.create(
                booking=booking,
                transaction_id=transaction_id,
                amount=booking.total_price,
                currency='ETB',
                status='pending'
            )
            
            # Prepare Chapa API request
            headers = {
                'Authorization': f'Bearer {settings.CHAPA_SECRET_KEY}',
                'Content-Type': 'application/json'
            }
            
            payload = {
                'amount': str(booking.total_price),
                'currency': 'ETB',
                'email': booking.user.email,
                'first_name': booking.user.first_name or 'Customer',
                'last_name': booking.user.last_name or '',
                'tx_ref': transaction_id,
                'callback_url': f'{settings.BACKEND_URL}/api/payments/webhook/',
                'return_url': serializer.validated_data.get('return_url'),
                'customization': {
                    'title': 'ALX Travel App',
                    'description': f'Booking for {booking.listing.title}',
                },
                'meta': {
                    'booking_id': booking.id,
                    'user_id': booking.user.id,
                    'listing_id': booking.listing.id
                }
            }
            
            # Make API call to Chapa
            response = requests.post(
                settings.CHAPA_API_URL,
                headers=headers,
                data=json.dumps(payload)
            )
            
            if response.status_code == 200:
                data = response.json()
                if data['status'] == 'success':
                    # Update payment with Chapa response
                    payment.chapa_transaction_id = data['data']['tx_ref']
                    payment.checkout_url = data['data']['checkout_url']
                    payment.payment_data = data
                    payment.save()
                    
                    return Response({
                        'message': 'Payment initiated successfully',
                        'checkout_url': payment.checkout_url,
                        'transaction_id': payment.transaction_id,
                        'status': payment.status
                    }, status=status.HTTP_200_OK)
                else:
                    payment.status = 'failed'
                    payment.save()
                    return Response({
                        'error': 'Failed to initiate payment with Chapa',
                        'details': data.get('message', 'Unknown error')
                    }, status=status.HTTP_400_BAD_REQUEST)
            else:
                payment.status = 'failed'
                payment.save()
                return Response({
                    'error': 'Chapa API error',
                    'details': response.text
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Booking.DoesNotExist:
            return Response(
                {'error': 'Booking not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['get'], url_path='verify')
    def verify_payment(self, request, pk=None):
        """
        Verify payment status with Chapa API
        """
        payment = self.get_object()
        
        if payment.status == 'successful':
            return Response({
                'message': 'Payment already verified',
                'status': payment.status
            })
        
        headers = {
            'Authorization': f'Bearer {settings.CHAPA_SECRET_KEY}',
        }
        
        try:
            verify_url = f"{settings.CHAPA_VERIFY_URL}{payment.chapa_transaction_id or payment.transaction_id}"
            response = requests.get(verify_url, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if data['status'] == 'success':
                    # Update payment status
                    payment.status = 'successful'
                    payment.payment_method = data['data'].get('payment_method', '')
                    payment.payment_data = data
                    payment.save()
                    
                    # Update booking status
                    booking = payment.booking
                    booking.status = 'confirmed'
                    booking.save()
                    
                    # Send confirmation email
                    send_payment_confirmation_email.delay(
                        booking.user.email,
                        booking.booking_reference,
                        str(payment.amount)
                    )
                    
                    return Response({
                        'message': 'Payment verified successfully',
                        'status': payment.status,
                        'booking_status': booking.status
                    })
                else:
                    payment.status = 'failed'
                    payment.save()
                    return Response({
                        'error': 'Payment verification failed',
                        'status': payment.status
                    })
            else:
                return Response({
                    'error': 'Failed to verify payment',
                    'details': response.text
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='webhook', permission_classes=[])
    def payment_webhook(self, request):
        """
        Handle Chapa payment webhook
        """
        # Verify webhook signature (implement based on Chapa documentation)
        # For now, we'll process the webhook data
        
        try:
            webhook_data = request.data
            
            # Verify this is a valid Chapa webhook
            # Add signature verification here
            
            transaction_ref = webhook_data.get('tx_ref')
            if not transaction_ref:
                return Response({'error': 'No transaction reference'}, status=400)
            
            try:
                payment = Payment.objects.get(transaction_id=transaction_ref)
                
                if webhook_data.get('status') == 'success':
                    payment.status = 'successful'
                    payment.chapa_transaction_id = webhook_data.get('id', '')
                    payment.payment_method = webhook_data.get('payment_method', '')
                    payment.payment_data = webhook_data
                    payment.save()
                    
                    # Update booking
                    booking = payment.booking
                    booking.status = 'confirmed'
                    booking.save()
                    
                    # Send confirmation email
                    send_payment_confirmation_email.delay(
                        booking.user.email,
                        booking.booking_reference,
                        str(payment.amount)
                    )
                    
                elif webhook_data.get('status') == 'failed':
                    payment.status = 'failed'
                    payment.save()
                    
                return Response({'status': 'webhook processed'})
                
            except Payment.DoesNotExist:
                return Response({'error': 'Payment not found'}, status=404)
                
        except Exception as e:
            return Response({'error': str(e)}, status=500)
