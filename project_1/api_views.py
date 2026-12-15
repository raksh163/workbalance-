from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import UserProfile
from .services import get_employee_workload_summaries
from .serializers import EmployeeWorkloadSerializer


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def employee_workload_api(request):

    profile = getattr(request.user, 'profile', None)

    if profile is None or profile.role != UserProfile.Role.MANAGER:
        return Response({'error': 'Access denied'}, status=403)

    summaries = get_employee_workload_summaries()
    serializer = EmployeeWorkloadSerializer(summaries, many=True)

    return Response(serializer.data)