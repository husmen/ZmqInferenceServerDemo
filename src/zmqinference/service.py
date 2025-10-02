"""Main classes for ZmqInference"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Union, cast

from datastreamcorelib.datamessage import PubSubDataMessage
from datastreamcorelib.imagemessage import PubSubImageMessage
from datastreamcorelib.pubsub import PubSubMessage, Subscription
from datastreamservicelib.reqrep import REPMixin, REQMixin
from datastreamservicelib.service import SimpleService

from .detector import ObjectDetector
from .image_fetcher import ImageFetcher

LOGGER = logging.getLogger(__name__)


# FIXME: Check this name is good (and PEP8 compliant)
# NOTE: SimpleService does implicit magic, if you don't want that: inherit from BaseService instead
# NOTE: if you need both REPMixin, REQMixin there is also FullService baseclass you can use instead of SimpleService
# here listed separately for example. REPMixin also does a lot of implicit magick, you might not want to leave
# it here unless you need it and definitely go read on how it works.
# If/when you remove these mixins make sure to do something about the related tests too
@dataclass
class ZmqinferenceService(REPMixin, REQMixin, SimpleService):
    """Main class for ZmqInference"""

    def __post_init__(self) -> None:
        """Initialize detector and image fetcher"""
        self.detector: ObjectDetector = ObjectDetector()
        self.image_fetcher: ImageFetcher = ImageFetcher(self.config)
        self._model_loaded = False

    # FIXME: This is here for completeness sake, if you do not need it remove it
    async def teardown(self) -> None:
        """Called once by the run method before exiting"""
        # do something or remove this whole method
        await asyncio.sleep(0.001)
        # Remember to let SimpleServices own teardown work too.
        await super().teardown()

    # FIXME: This is here for completeness sake, if you do not need it remove it
    #        Generally you want to use *reload* below for setup type things
    async def setup(self) -> None:
        """Called once by the run method before wating for exitcode to be set"""
        # Load the model during setup
        if not self._model_loaded:
            model_config = self.config.get("model", {})
            await self.detector.load_model(
                model_path=model_config.get("model_path", "models/yolov8n.onnx"),
                device=model_config.get("device", "cpu"),
                confidence_threshold=model_config.get("confidence_threshold", 0.5),
                iou_threshold=model_config.get("iou_threshold", 0.45),
                input_size=model_config.get("input_size", [640, 640]),
            )
            self._model_loaded = True
        # Remember to let SimpleServices own setup work too.
        await super().setup()

    async def detect_from_urls(self, urls: List[str]) -> Dict[str, Any]:
        """REP endpoint: accepts list of URLs, returns detection results"""
        start_time = time.time()

        # Fetch images
        images = await self.image_fetcher.fetch_images_batch(urls)

        # Run detection on successfully fetched images
        results: Dict[str, Any] = {}
        successful = 0
        failed = 0

        for url, image in zip(urls, images):
            if image is not None:
                detections = await self.detector.detect(image)
                results[url] = {
                    "success": True,
                    "detections": [
                        {"class": det.class_name, "confidence": det.confidence, "bbox": det.bbox} for det in detections
                    ],
                }
                successful += 1
            else:
                results[url] = {"success": False, "error": "Failed to fetch image"}
                failed += 1

        processing_time_ms = (time.time() - start_time) * 1000

        return {
            "results": results,
            "metadata": {
                "total_urls": len(urls),
                "successful": successful,
                "failed": failed,
                "processing_time_ms": round(processing_time_ms, 2),
            },
        }

    async def echo(self, *args: Any) -> Any:
        """return the args, this method is magically found by REPMixin and used to construct the REPly"""
        _ = self
        await asyncio.sleep(0.01)
        return args

    def reload(self) -> None:
        """Load configs, restart sockets"""
        super().reload()
        # Do something

        # Example task PUBlishing messages forever (using the inbuilt task tracker helper)
        self.tm.create_task(self.example_message_sender("footopic"), name="looping_sender")
        self.tm.create_task(self.example_image_sender(), name="image_sender_loop")
        # Example task doing REQuests forever (using the inbuilt task tracker helper)
        self.tm.create_task(self.example_request_task(), name="looping_requester")

        # Example subscription for receiving messages (specifically DataMessages)
        sub = Subscription(
            self.config["zmq"]["pub_sockets"][0],  # Listen to our own heartbeat
            "HEARTBEAT",
            self.example_message_callback,
            decoder_class=PubSubDataMessage,
            # This is just an example, don't pass metadata you don't intent to use
            metadata={"somekey": "somevalue"},
        )
        self.psmgr.subscribe_async(sub)
        # Example subscription for receiving imagemessages
        sub_img = Subscription(
            self.config["zmq"]["pub_sockets"][0],  # Listen to our own heartbeat
            "frames",  # subscroption topics are *prefixes*, check also the sender task
            self.example_image_callback,
            decoder_class=PubSubImageMessage,
        )
        self.psmgr.subscribe_async(sub_img)

    async def example_request_task(self) -> None:
        """Do a REQuest to the echo method every 1s"""
        try:
            while True:
                # Use our own REP socket to REQuest from since we know that to expect there
                req_uri = self.config["zmq"]["rep_sockets"][0]
                reply = await self.send_command(req_uri, "echo", "plink", "plom", raise_on_insane=True)
                LOGGER.info("Got reply {}".format(reply))
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            # Handle cancellations gracefully
            pass
        return None

    async def example_message_callback(self, sub: Subscription, msg: PubSubMessage) -> None:
        """Callback for the example subscription"""
        # We know it's actually datamessage but the broker deals with the parent type
        msg = cast(PubSubDataMessage, msg)
        LOGGER.info("Got {} (sub.metadata={})".format(msg, sub.metadata))
        # TODO: Do something with the message we got, maybe send some procsessing results out.
        outmsg = PubSubDataMessage(topic="bartopic")
        # PUBlish the message
        await self.psmgr.publish_async(outmsg)

    async def example_message_sender(self, topic: Union[bytes, str]) -> None:
        """Send messages in a loop, the topic is just an example for passing typed arguments"""
        msgno = 0
        try:
            while self.psmgr.default_pub_socket and not self.psmgr.default_pub_socket.closed:
                msgno += 1
                msg = PubSubDataMessage(topic=topic)
                msg.data.update(
                    {
                        "msgno": msgno,
                    }
                )
                # FIXME: This is just for example, in general it is a bad idea to log every message
                #        You can always use testsubscriber to see what you publish.
                LOGGER.debug("Publishing {}".format(msg))
                await self.psmgr.publish_async(msg)
                await asyncio.sleep(0.5)
        except asyncio.CancelledError:
            # Handle cancellations gracefully
            pass
        return None

    async def example_image_sender(self) -> None:
        """Send images"""
        msgno = 0
        try:
            while self.psmgr.default_pub_socket and not self.psmgr.default_pub_socket.closed:
                msgno += 1
                msg = PubSubImageMessage("frames_foobar")
                msg.data.update(
                    {
                        "msgno": msgno,
                    }
                )
                # Single green pixel
                msg.imgdata = bytes((0, 255, 0))
                msg.imginfo["format"] = "rgb8"
                msg.imginfo["w"] = 1
                msg.imginfo["h"] = 1
                # FIXME: This is just for example, in general it is a bad idea to log every message
                #        You can always use testsubscriber to see what you publish.
                LOGGER.debug("Publishing {}".format(msg))
                await self.psmgr.publish_async(msg)
                await asyncio.sleep(0.5)
        except asyncio.CancelledError:
            # Handle cancellations gracefully
            pass
        return None

    async def example_image_callback(self, sub: Subscription, msg: PubSubMessage) -> None:
        """Callback for the image subscription"""
        # We know it's actually imagemessage but the broker deals with the parent type
        msg = cast(PubSubImageMessage, msg)
        _ = sub
        LOGGER.info("Got image {}".format(msg))
        # Always check the image format, rgb8 vs bgr8 confusion will not cause exceptions
        # but your code will fail in unexpected ways.
        if msg.imginfo["format"] == "rgb8":
            pass
        if msg.imginfo["format"] == "bgr8":
            pass
        if msg.imginfo["format"] == "mono8":
            pass
