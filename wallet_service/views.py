from django.shortcuts import render

# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from .models import Wallet, Ledger
from .serializers import TransactionSerializer

# wallet_service/urls.py
from django.urls import path
from django.http import JsonResponse,HttpResponse

def root_view(request):
    return HttpResponse("Welcome to wallet service:")



def get_wallet(user_id, asset_type_id):
    return Wallet.objects.select_for_update().get(user_id=user_id, asset_type_id=asset_type_id)

class WalletBalanceView(APIView):
    def get(self, request, user_id, asset_type_id):
        try:
            wallet = Wallet.objects.get(user_id=user_id, asset_type_id=asset_type_id)
            return Response({"balance": wallet.balance})
        except Wallet.DoesNotExist:
            return Response({"error": "Wallet not found"}, status=status.HTTP_404_NOT_FOUND)


class WalletTopUpView(APIView):
    def post(self, request, user_id, asset_type_id):
        serializer = TransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data['amount']
        transaction_id = serializer.validated_data['transaction_id']

        with transaction.atomic():
            wallet = get_wallet(user_id, asset_type_id)
            if Ledger.objects.filter(transaction_id=transaction_id).exists():
                return Response({"balance": wallet.balance})
            wallet.balance += amount
            wallet.save()
            Ledger.objects.create(wallet=wallet, amount=amount, type='TOPUP', transaction_id=transaction_id)
            return Response({"balance": wallet.balance})


class WalletBonusView(APIView):
    def post(self, request, user_id, asset_type_id):
        serializer = TransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data['amount']
        transaction_id = serializer.validated_data['transaction_id']

        with transaction.atomic():
            wallet = get_wallet(user_id, asset_type_id)
            if Ledger.objects.filter(transaction_id=transaction_id).exists():
                return Response({"balance": wallet.balance})
            wallet.balance += amount
            wallet.save()
            Ledger.objects.create(wallet=wallet, amount=amount, type='BONUS', transaction_id=transaction_id)
            return Response({"balance": wallet.balance})


class WalletSpendView(APIView):
    def post(self, request, user_id, asset_type_id):
        serializer = TransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data['amount']
        transaction_id = serializer.validated_data['transaction_id']

        with transaction.atomic():
            wallet = get_wallet(user_id, asset_type_id)
            if Ledger.objects.filter(transaction_id=transaction_id).exists():
                return Response({"balance": wallet.balance})
            if wallet.balance < amount:
                return Response({"error": "Insufficient balance"}, status=status.HTTP_400_BAD_REQUEST)
            wallet.balance -= amount
            wallet.save()
            Ledger.objects.create(wallet=wallet, amount=-amount, type='SPEND', transaction_id=transaction_id)
            return Response({"balance": wallet.balance})


# wallet/views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from .models import User, AssetType, Wallet, Ledger
from .serializers import UserSerializer, AssetTypeSerializer, WalletSerializer, LedgerSerializer

# ---------------- Users ----------------
class UsersAPIView(APIView):
    def get(self, request):
        users = User.objects.all()
        serializer = UserSerializer(users, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = UserSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------- Assets ----------------
class AssetsAPIView(APIView):
    def get(self, request):
        assets = AssetType.objects.all()
        serializer = AssetTypeSerializer(assets, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = AssetTypeSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------- Wallets ----------------
class WalletsAPIView(APIView):
    def get(self, request):
        wallets = Wallet.objects.all()
        serializer = WalletSerializer(wallets, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = WalletSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------- Ledger / Transactions ----------------
class LedgerAPIView(APIView):
    """
    GET  -> List all ledger transactions
    POST -> Perform a transaction (TOPUP, BONUS, SPEND)
    """
    def get(self, request):
        ledger = Ledger.objects.all()
        serializer = LedgerSerializer(ledger, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = LedgerSerializer(data=request.data)
        if serializer.is_valid():
            wallet_id = serializer.validated_data['wallet'].id
            amount = serializer.validated_data['amount']
            tx_type = serializer.validated_data['type']

            # Transactional balance update
            wallet = Wallet.objects.select_for_update().get(id=wallet_id)
            with transaction.atomic():
                if tx_type == 'SPEND' and wallet.balance < amount:
                    return Response({"error": "Insufficient balance"}, status=status.HTTP_400_BAD_REQUEST)
                
                # Update balance
                if tx_type in ['TOPUP', 'BONUS']:
                    wallet.balance += amount
                else:
                    wallet.balance -= amount
                wallet.save()

                # Save ledger
                serializer.save(wallet=wallet)

            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
