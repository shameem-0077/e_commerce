from oauth2_provider.models import AccessToken, RefreshToken


def revoke_oauth2_tokens(user):
    # Revoke all access tokens for the user
    AccessToken.objects.filter(user=user).delete()

    # Revoke all refresh tokens for the user
    RefreshToken.objects.filter(user=user).delete()