/**
 * Auth0 Post-Login Action for profile sync.
 * Add SYNC_SECRET in Action secrets and deploy to Login flow.
 */
exports.onExecutePostLogin = async (event, api) => {
  try {
    const syncUrl = "https://api.yourapp.com/internal/sync";
    await fetch(syncUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "x-internal-secret": event.secrets.SYNC_SECRET,
      },
      body: JSON.stringify({
        sub: event.user.user_id,
        email: event.user.email,
        display_name: event.user.name,
        avatar_url: event.user.picture,
      }),
    });
  } catch (e) {
    // Never block login if sync fails.
    console.error("Profile sync failed:", e.message);
  }
};
