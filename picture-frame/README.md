# Picture Frame Animation

A polaroid-style post flies onto your video as picture-in-picture. Your clip or photo plays inside the frame, the heart turns red with a little pop, and then the frame flies away.

![Picture Frame demo](examples/demo.gif)

Created by [Sandy Smith](https://iamsandysmith.com) with Claude. It's free to use under the MIT License.

## What you need

- **Python 3.9 or newer**: [python.org/downloads](https://www.python.org/downloads/)
- **FFmpeg**: on Windows run `winget install ffmpeg`, on a Mac run `brew install ffmpeg`
- Three Python packages: `pip install -r requirements.txt` (run this inside the `picture-frame` folder)

## Use it

```
python picture_frame.py main.mp4 out.mp4 --media clip.mp4 --start 2 --end 7
```

That puts the frame on screen from second 2 to second 7 of `main.mp4`, playing `clip.mp4` inside it. Your original audio is kept.

A photo works too:

```
python picture_frame.py main.mp4 out.mp4 --media photo.jpg --start 2 --end 7
```

Before you render the whole video, check a few frames first. This saves PNGs instead of a video:

```
python picture_frame.py main.mp4 check.png --media clip.mp4 --start 2 --end 7 --still 3,5
```

## Options

| Option | What it does | Default |
| --- | --- | --- |
| `--media` | Video or photo shown inside the frame | A still from your main video |
| `--media-from` | Where to start inside the media video, in seconds | `0` |
| `--start` / `--end` | When the frame is on screen, in seconds | required |
| `--size` | Frame width as a share of the screen width | `0.58` |
| `--x` / `--y` | Where the frame lands, as shares of width and height | `0.5` / `0.75` |
| `--tilt` | Resting tilt in degrees | `-4` |
| `--heart-at` | Seconds after landing before the heart turns red | `0.8` |
| `--caption` | Text under the icons | `Like. Comment. Share!` |
| `--frame` | Your own frame PNG (see below) | the built-in frame |
| `--still` | Save check frames at these seconds instead of a video | |
| `--save-frame` | Save the built-in frame as a PNG and stop | |

On a vertical talking-head video, the default spot (`--y 0.75`) keeps the frame below your face.

## Use your own frame

The built-in frame is drawn in code. You can also design your own and pass it with `--frame my_frame.png`. Your PNG needs:

1. **One big pure-black area.** This is where your media plays.
2. **A dark outline heart** as the leftmost icon in the row just under the black area. This is what turns red.

To start from the built-in frame and restyle it, run `python picture_frame.py --save-frame my_frame.png`. Only share frames whose artwork you own or have the right to share.

## License

MIT © 2026 Sandy Smith. See [LICENSE](../LICENSE).

Part of [Sandy Smith's free animations](../README.md).
