import json
import time

from pywebpush import webpush, WebPushException

from logger import Logger
import shared


class NotificationManager:
    def __init__(self, vapid_private_key, cooldown=15):
        self.cooldown = cooldown
        self.vapid_private_key = vapid_private_key

        self.time_at_last_notification = time.time()

    def new_notification(self, title, message, with_cooldown=False):
        if with_cooldown and (
            time.time() - self.time_at_last_notification < self.cooldown
        ):
            Logger.debug("New notification ignored to avoid spam")
            return

        Logger.info("New notification")

        with shared.user_notification_data_lock:
            for subscription_info in shared.user_notification_data:
                # Sends notification to all subscribed service worker details
                try:
                    webpush(
                        subscription_info=subscription_info,
                        data=json.dumps(
                            {"title": title, "message": message}
                        ),  # Actual message
                        vapid_private_key=self.vapid_private_key,
                        vapid_claims={
                            "sub": "mailto:WilkesJ5@cardiff.ac.uk",  # Required
                        },
                    )

                    Logger.info("Notification pushed successfully")

                except WebPushException as ex:
                    Logger.warning("Failed to push notification > " + repr(ex))

        self.time_at_last_notification = time.time()
