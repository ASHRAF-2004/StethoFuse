# Listening sample

Diogo Pessoa, Bruno Rocha, Claas Strodthoff, Maria Gomes, Guilherme Rodrigues, Georgios Petmezas,
Grigorios-Aris Cheimariotis, Vassilis Kilintzis, Evangelos Kaimakamis, Nicos Maglaveras, Alda Marques,
Inéz Frerichs, Paulo de Carvalho and Rui Pedro Paiva (2023).
BRACETS: Bimodal Repository of Auscultation Coupled with Electrical Impedance Thoracic Signals, version 1.
https://doi.org/10.17632/f43c7snks5.1
Licence: Creative Commons Attribution 4.0 International — https://creativecommons.org/licenses/by/4.0/

Original recording: `Data/67/Sound/EXTD/67_01_AAL.wav`, an adult patient, front left of the chest. One
stethoscope recorded heart and lung together, so this is a real mix and not a computer mix. The
published part contains no speech.

Changes: the public original is seconds 4 to 12 of the recording with unchanged PCM samples and a new
WAV header. The heart and lung files are the same excerpt of the application's own output, made with
PENN (Wang et al., 2026, https://github.com/HsiWu/PENN-for-chest-sound-separation): heart below 250 Hz,
and lung 60-1200 Hz as three parts PENN's lung and one part the filtered recording.

See provenance.json for the exact hashes. All three tracks use one shared playback gain of 2. The files
are not normalized. This is a product demonstration, not an evaluation and not a clinical claim. The
dataset authors do not endorse StethoFuse.
