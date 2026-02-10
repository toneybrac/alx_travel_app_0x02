# ALX Travel App - Payment Integration with Chapa API

## Overview
This project integrates the Chapa Payment Gateway into a Django-based travel booking application. It provides secure payment initiation, verification, and status handling for bookings.

## Features
- Secure payment processing via Chapa API
- Payment status tracking and management
- Webhook handling for payment notifications
- Email confirmation using Celery background tasks
- RESTful API endpoints for payment operations

## Setup Instructions

### 1. Prerequisites
- Python 3.8+
- Django 4.0+
- PostgreSQL
- Redis (for Celery)
- Chapa Developer Account

### 2. Installation

```bash
# Clone the repository
git clone <repository-url>
cd alx_travel_app_0x02

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
