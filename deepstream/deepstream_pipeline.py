import os
import sys
import gi
import psycopg2

gi.require_version("Gst", "1.0")
from gi.repository import Gst, GLib
import pyds

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_NAME = os.getenv("POSTGRES_DB", "vehicle_analytics")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "postgres")

RTSP_URI = os.getenv("RTSP_URI", "rtsp://localhost:8554/traffic")
PRIMARY_CFG = os.getenv("PRIMARY_CFG", "deepstream/config_infer_primary.txt")
TRACKER_CFG = os.getenv("TRACKER_CFG", "deepstream/config_tracker_NvDCF.yml")
COLOR_CFG = os.getenv("COLOR_CFG", "deepstream/config_infer_secondary_color.txt")
ANALYTICS_CFG = os.getenv("ANALYTICS_CFG", "deepstream/config_nvdsanalytics.txt")

VEHICLE_CLASSES = {0: "car", 2: "motorcycle", 3: "bus", 7: "truck"}
counted_keys = set()


def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
    )


def insert_vehicle_event(vehicle_id: int, vehicle_type: str, color: str, direction: str):
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO vehicle_events (vehicle_id, vehicle_type, color, direction, timestamp)
                VALUES (%s, %s, %s, %s, NOW())
                """,
                (vehicle_id, vehicle_type, color, direction),
            )
        conn.commit()
    except Exception as exc:
        print(f"[DB ERROR] Failed to insert event: {exc}", file=sys.stderr)
    finally:
        if conn:
            conn.close()


def extract_color_from_meta(obj_meta) -> str:
    user_meta_list = obj_meta.obj_user_meta_list
    while user_meta_list is not None:
        user_meta = pyds.NvDsUserMeta.cast(user_meta_list.data)
        if user_meta and user_meta.base_meta.meta_type == pyds.NvDsMetaType.NVDSINFER_TENSOR_OUTPUT_META:
            pass
        user_meta_list = user_meta_list.next

    classifier_meta_list = obj_meta.classifier_meta_list
    while classifier_meta_list is not None:
        cls_meta = pyds.NvDsClassifierMeta.cast(classifier_meta_list.data)
        if cls_meta and cls_meta.unique_component_id == 2:
            label_info_list = cls_meta.label_info_list
            while label_info_list is not None:
                info = pyds.NvDsLabelInfo.cast(label_info_list.data)
                if info and info.result_label:
                    return info.result_label.lower()
                label_info_list = label_info_list.next
        classifier_meta_list = classifier_meta_list.next

    return "other"


def analytics_src_pad_buffer_probe(pad, info, _u_data):
    gst_buffer = info.get_buffer()
    if not gst_buffer:
        return Gst.PadProbeReturn.OK

    batch_meta = pyds.gst_buffer_get_nvds_batch_meta(hash(gst_buffer))
    if not batch_meta:
        return Gst.PadProbeReturn.OK

    frame_meta_list = batch_meta.frame_meta_list
    while frame_meta_list is not None:
        frame_meta = pyds.NvDsFrameMeta.cast(frame_meta_list.data)
        obj_meta_list = frame_meta.obj_meta_list

        while obj_meta_list is not None:
            obj_meta = pyds.NvDsObjectMeta.cast(obj_meta_list.data)
            object_id = int(obj_meta.object_id)
            class_id = int(obj_meta.class_id)
            vehicle_type = VEHICLE_CLASSES.get(class_id, obj_meta.obj_label or "vehicle")
            color = extract_color_from_meta(obj_meta)

            analytics_meta_list = obj_meta.obj_user_meta_list
            while analytics_meta_list is not None:
                user_meta = pyds.NvDsUserMeta.cast(analytics_meta_list.data)
                if user_meta and user_meta.base_meta.meta_type == pyds.NvDsMetaType.NVDS_USER_FRAME_META_EXAMPLE:
                    pass
                if user_meta and user_meta.base_meta.meta_type == pyds.NvDsMetaType.NVDS_USER_OBJ_META_EXAMPLE:
                    pass

                # nvdsanalytics line-crossing metadata check
                try:
                    ana_obj_meta = pyds.NvDsAnalyticsObjInfo.cast(user_meta.user_meta_data)
                    crossed_lines = list(ana_obj_meta.dirStatus) if hasattr(ana_obj_meta, "dirStatus") else []
                    lc_status = list(ana_obj_meta.lcStatus) if hasattr(ana_obj_meta, "lcStatus") else []
                    for line_name in lc_status:
                        direction = "IN" if "IN" in line_name.upper() else "OUT"
                        dedup_key = (object_id, direction)
                        if object_id >= 0 and dedup_key not in counted_keys:
                            counted_keys.add(dedup_key)
                            print(f"[EVENT] id={object_id} type={vehicle_type} color={color} dir={direction}")
                            insert_vehicle_event(object_id, vehicle_type, color, direction)
                except Exception:
                    pass

                analytics_meta_list = analytics_meta_list.next

            obj_meta_list = obj_meta_list.next

        frame_meta_list = frame_meta_list.next

    return Gst.PadProbeReturn.OK


def build_pipeline():
    Gst.init(None)
    pipeline = Gst.Pipeline.new("vehicle-analytics-deepstream")

    source = Gst.ElementFactory.make("uridecodebin", "rtsp-source")
    source.set_property("uri", RTSP_URI)

    streammux = Gst.ElementFactory.make("nvstreammux", "stream-muxer")
    streammux.set_property("batch-size", 1)
    streammux.set_property("width", 1280)
    streammux.set_property("height", 720)
    streammux.set_property("batched-push-timeout", 40000)

    pgie = Gst.ElementFactory.make("nvinfer", "primary-vehicle-detector")
    pgie.set_property("config-file-path", PRIMARY_CFG)

    tracker = Gst.ElementFactory.make("nvtracker", "nv-tracker")
    tracker.set_property("ll-config-file", TRACKER_CFG)
    tracker.set_property("ll-lib-file", "/opt/nvidia/deepstream/deepstream/lib/libnvds_nvmultiobjecttracker.so")
    tracker.set_property("tracker-width", 640)
    tracker.set_property("tracker-height", 384)

    sgie_color = Gst.ElementFactory.make("nvinfer", "secondary-color-classifier")
    sgie_color.set_property("config-file-path", COLOR_CFG)

    nvanalytics = Gst.ElementFactory.make("nvdsanalytics", "line-crossing-analytics")
    nvanalytics.set_property("config-file-path", ANALYTICS_CFG)

    sink = Gst.ElementFactory.make("fakesink", "fake-sink")
    sink.set_property("sync", False)

    for elem in [streammux, pgie, tracker, sgie_color, nvanalytics, sink]:
        if not elem:
            raise RuntimeError("Failed to create a GStreamer/DeepStream element")
        pipeline.add(elem)

    pipeline.add(source)

    def on_pad_added(_src, pad):
        caps = pad.get_current_caps()
        if not caps:
            return
        name = caps.get_structure(0).get_name()
        if name.startswith("video/"):
            sink_pad = streammux.get_request_pad("sink_0")
            if sink_pad and not sink_pad.is_linked():
                pad.link(sink_pad)

    source.connect("pad-added", on_pad_added)

    streammux.link(pgie)
    pgie.link(tracker)
    tracker.link(sgie_color)
    sgie_color.link(nvanalytics)
    nvanalytics.link(sink)

    analytics_src_pad = nvanalytics.get_static_pad("src")
    if analytics_src_pad:
        analytics_src_pad.add_probe(Gst.PadProbeType.BUFFER, analytics_src_pad_buffer_probe, None)

    return pipeline


def main():
    pipeline = build_pipeline()
    loop = GLib.MainLoop()
    bus = pipeline.get_bus()
    bus.add_signal_watch()

    def on_message(_bus, message):
        msg_type = message.type
        if msg_type == Gst.MessageType.EOS:
            print("[INFO] End of stream")
            loop.quit()
        elif msg_type == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            print(f"[ERROR] {err}: {debug}", file=sys.stderr)
            loop.quit()
        return True

    bus.connect("message", on_message)
    pipeline.set_state(Gst.State.PLAYING)
    print(f"[INFO] DeepStream pipeline running on {RTSP_URI}")

    try:
        loop.run()
    except KeyboardInterrupt:
        print("[INFO] Stopping pipeline...")
    finally:
        pipeline.set_state(Gst.State.NULL)


if __name__ == "__main__":
    main()