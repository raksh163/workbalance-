from rest_framework import serializers


class EmployeeWorkloadSerializer(serializers.Serializer):
    employee_id = serializers.IntegerField(source='profile.user_id')
    name = serializers.CharField(source='profile.display_name')
    active_points = serializers.IntegerField()
    capacity_pts = serializers.IntegerField()
    remaining_points = serializers.IntegerField()
    workload_pct = serializers.IntegerField()
    band_key = serializers.CharField()
    band_label = serializers.CharField()