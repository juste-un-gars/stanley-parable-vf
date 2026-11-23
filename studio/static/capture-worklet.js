// Capture du micro, bloc par bloc, avec l'horodatage exact de l'horloge audio
// (permet d'aligner la prise sur le décompte et la bande rythmo au échantillon près).
class Capture extends AudioWorkletProcessor {
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch && ch.length) {
      this.port.postMessage({ frame: currentFrame, data: ch.slice(0) });
    }
    return true;
  }
}
registerProcessor('capture', Capture);
