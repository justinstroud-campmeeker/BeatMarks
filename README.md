> ***Developed with Claude Code assistance alongside a human you can reliably poke with a stick. Mainly to speed development as Claude is faster at ingesting API documentation than my pathetic little meat brain.***

# Beat Marks

Put a Sequencer mark on every beat of your music. Animate to the beat, line up cuts and time
choreography without counting frames.

If you'd like to watch a video tutorial, [I made one of those here](https://youtu.be/vumttzV5WwE).

- Enter a BPM and get a mark on every beat to the end of the playback range.
- Marks are labeled by bar and beat (`1.2`, `1.3` ... `2.1`). The first beat is red and the first beat of each bar is orange.
- Your own marks are saved first, and **Restore Marks** puts them back exactly as they were.
- No drift: every beat is computed from the first beat, with sub-frame precision.
- Every action can be undone with Ctrl+Z.

## Roadmap
*More of a collection of things I'm going to try and get to if a) I remember and b) have the time*

- Package this on itch.io.
- Post to Fab.
- ~~Notify any channels that might contain people that would find some value in this little doo-dad.~~
- ~~Allow the import of a MIDI track (a single-track MIDI file.) This can be used to synchronize things outside of the scope of just the beats/tempo constraint. For example, if you want to have an animation play during a specific region of your sequence, you would have a MIDI note that starts where you want the animation to kick off and lasts as long as you want the animation to play. These "MIDI note markers" would be placed in a different color so you can spot them among the other markers. There should be an option to generate MIDI markers only, beat markers only, or both at the same time.~~ **This (and associated documentation) should be committed/pushed to the repo shortly as the feature is under active development.**

## Requirements

- **Unreal Engine 5.9 or newer**
- Python. The plugin turns on the engine plugins it needs automatically:
  Python Editor Script Plugin, Sequencer Scripting and Editor Scripting Utilities.
  All three come with Unreal Engine, so there's nothing else to install.

## Install

1. Copy the `BeatMarks` folder into your project's `Plugins` folder
   (create `Plugins` next to your `.uproject` if it doesn't exist):
   ```
   MyProject/
     MyProject.uproject
     Plugins/
       BeatMarks/
         BeatMarks.uplugin
   ```
2. Restart the editor. If it asks whether to enable the plugin, click **Yes**.
   You can also enable it in **Edit > Plugins** by searching for "Beat Marks".

## Use

1. Open a Level Sequence. In Sequencer, move the playhead to the first downbeat of the song,
   press **M** to add a mark, then double-click the mark and rename it **`FIRST_BEAT`**.
2. Click **Beat Marks > Place Beats...** in the Sequencer toolbar
   (also under **Tools > Beat Marks** in the main menu).
3. Enter the tempo and beats per bar, then click **OK**.

**Where the beats start:**

1. A mark labeled exactly `FIRST_BEAT` (all caps), or
2. the earliest mark, or
3. the start of the sequence's playback range.

**To re-sync:** drag the red `FIRST_BEAT` mark to the correct spot and click **Place Beats...** again.

**To get your marks back:** click **Beat Marks > Restore Marks**. The beat marks are removed and
your saved marks come back. Your own `FIRST_BEAT` mark moves to wherever you last dragged the red one.
Marks you added while the beats were showing are kept too.

Your saved marks are stored inside the Level Sequence asset, so **save the sequence** after placing beats.

## MIDI File Import

Documentation is underway

## Notes

- Beat marks are identified by `[BeatMarks]` in their comment. Editing that comment makes the mark one of
  yours, so it's kept instead of removed.
- The tempo and beats per bar are remembered for each sequence.
- If you've opened a shot inside a larger sequence, the marks go in the shot you're viewing.

## License

Initial author: Justin Stroud / justinstroud-campmeeker

MIT. See [LICENSE](LICENSE).
