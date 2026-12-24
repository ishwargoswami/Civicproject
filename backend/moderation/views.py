from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from core.net import client_ip, keyed_hash
from core.permissions import IsPlatformAdmin
from core.throttles import ContentReportThrottle

from .models import ContentReport, UserBlock
from .serializers import (
    ContentReportCreateSerializer,
    ContentReportSerializer,
    UserBlockSerializer,
)
from .services import decide


class ContentReportListCreateView(generics.ListAPIView):
    """Anyone may report content. Only platform admins see the queue.

    Officials are left out on purpose: they could otherwise hide complaints
    about their own work.
    """

    serializer_class = ContentReportSerializer
    filter_backends = []

    def get_permissions(self):
        if self.request.method == 'POST':
            return [permissions.AllowAny()]
        return [IsPlatformAdmin()]

    def get_throttles(self):
        return [ContentReportThrottle()] if self.request.method == 'POST' else []

    def get_queryset(self):
        wanted = self.request.query_params.get('status', 'open')
        return ContentReport.objects.filter(status=wanted).select_related(
            'issue__reported_by', 'comment__user'
        )

    def post(self, request):
        serializer = ContentReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user if request.user.is_authenticated else None
        ContentReport.objects.get_or_create(
            issue=data.get('issue'),
            comment=data.get('comment'),
            reporter_key=f'u{user.pk}' if user else keyed_hash(client_ip(request)),
            defaults={'reporter': user, 'reason': data['reason'], 'note': data['note']},
        )
        return Response(
            {'message': 'Thank you. A moderator will review this.'},
            status=status.HTTP_201_CREATED,
        )


class ContentReportDecisionView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, pk):
        report = get_object_or_404(ContentReport, pk=pk)
        decide(report, action=request.data.get('action'), moderator=request.user)
        return Response(ContentReportSerializer(report).data)


class UserBlockListView(generics.ListAPIView):
    serializer_class = UserBlockSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = []

    def get_queryset(self):
        return self.request.user.blocks.select_related('blocked').order_by('-created_at')


class UserBlockView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, user_id):
        blocked = get_object_or_404(User, pk=user_id)
        if blocked == request.user:
            return Response(
                {'detail': 'You cannot block yourself.'}, status=status.HTTP_400_BAD_REQUEST
            )
        UserBlock.objects.get_or_create(blocker=request.user, blocked=blocked)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def delete(self, request, user_id):
        request.user.blocks.filter(blocked_id=user_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
