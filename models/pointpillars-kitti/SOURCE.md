# PointPillars KITTI

Checkpoint, model implementation and two KITTI example frames come from [ZhuLifa's PointPillars repository at revision 620e6b0](https://github.com/zhulf0804/PointPillars/tree/620e6b0d07e4cb37b7b0114f26b934e8be92a0ba). The model code's MIT license is included. The sample scans and camera images are from [KITTI](https://www.cvlibs.net/datasets/kitti/).

The checkpoint is pretrained/epoch_160.pth. Its SHA-256 is 482dfcf63b932cc5ccf012b4bbdad52aa51aa33becf87d0a39d61c39b377b5b1. The inference modules use the original trained network and weights plus local CPU voxelization and rotated suppression. Training operators are omitted.

The Windows runner uses the existing Python installation with PyTorch, NumPy and OpenCV. Sample reports include the calibrated KITTI camera and a top view. A separate float32 XYZI file uses the top view. Select its input axes and intensity divisor according to its data specification. Model coverage is the KITTI forward range. The preview displays predicted centers within 50 m. The class order is Pedestrian, Cyclist, Car. Output centers and heading angles use the left/back/up frame of the Day 13 guideline.
