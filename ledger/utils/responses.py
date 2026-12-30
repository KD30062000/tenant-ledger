from django.http import JsonResponse


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)
