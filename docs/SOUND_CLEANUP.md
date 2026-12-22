# Less heartbeat in the lung sound, and calmer starts

Changed on 22 December 2026 after listening tests by the owner. Live since 23 December 2026. The owner heard heartbeats in the lung sound,
some lung sound in the heart sound, and loud noise at the start of recordings. The code is in
`app/m1/penn_model.py`; the model version is `penn-250hz-60hz-lung-mix-0.25-v2`.

## What changed

1. **Lung mix.** PENN looks for the heart only below 250 Hz, so the filtered recording in the lung output still
   carries heartbeat. Its share is now one quarter instead of one half.
2. **Loud start.** When the first three seconds are more than twice as loud as the loud parts after them, they are
   turned down to that level, in both outputs. Nothing is cut or moved. A normal start and the original file stay unchanged.

## Results

Heart and lung recordings of different patients were mixed at three loudness levels (heart 5 dB quieter, equal,
5 dB louder). The choice was made on the validation patients (85 pairs, heart_regurgitation and ICBHI) and then
checked on 87 pairs of BMD-HS and KAUH. Those 87 pairs were already used once, for the first PENN decision.

| Lung sound, 87 check pairs | Equal mix (before) | One quarter (now) | True lung sound |
| --- | ---: | ---: | ---: |
| Heart-leak score, dB (higher is cleaner) | 6.19 | **9.83** | |
| Loudness jump at each heartbeat, dB (lower is better) | 1.89 | **0.15** | -0.81 |
| Closeness to the true sound, SI-SDR gain in dB | **4.43** | 3.94 | |

- The heart-leak score improves by 3.64 dB (95% interval 3.36 to 3.91). On the validation pairs it improves by 1.17 dB.
- The cost is 0.50 dB of closeness (95% interval 0.27 to 0.72). It is largest when the lung is louder than the
  heart (7.28 to 5.56 dB) and there is a gain when the lung is quieter (1.42 to 2.11 dB).
- About half of the test recordings have a loud start. The loudest part of it falls from about 11 dB above the
  rest to about 4 dB. These scores were measured without the loud-start step, because the true recordings contain
  the same start noise.

## What was tried and not used

- **Cleaning the heart sound between beats** (time-frequency mask, noise floor removal). It removed steady lung
  noise, but also murmurs, which lie between the beats. On 57 CirCor murmur recordings the murmur became 2.7 to 7.9 dB weaker.
  The heart output is therefore unchanged, and some lung sound can still be heard in it.
- **Turning the lung sound down at each heartbeat.** It cut holes into wheezes.
- **A lung mix that follows the loudness.** PENN's own loudness estimate hardly differs between the three levels.

PENN's heart output already makes murmurs about 4 dB weaker than in the true sound, so the murmur finding uses the original recording only.
