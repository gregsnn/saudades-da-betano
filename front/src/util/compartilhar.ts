// Entregar uma imagem pronta (a foto do bilhete): no celular, a folha de
// compartilhar do sistema (WhatsApp, Instagram...); no computador, a area de
// transferencia, para colar no WhatsApp Web ou no Discord - e, se o navegador
// nao deixar copiar, o arquivo baixado.

export type ComoFoi = "compartilhada" | "copiada" | "baixada" | "cancelada";

function noCelular() {
  return typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;
}

function baixar(blob: Blob, nome: string) {
  const endereco = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = endereco;
  link.download = nome;
  link.click();
  setTimeout(() => URL.revokeObjectURL(endereco), 10_000);
}

export async function compartilharImagem(blob: Blob, nome: string): Promise<ComoFoi> {
  const arquivo = new File([blob], nome, { type: "image/png" });
  if (noCelular() && navigator.canShare?.({ files: [arquivo] })) {
    try {
      await navigator.share({ files: [arquivo] });
      return "compartilhada";
    } catch (erro) {
      if ((erro as Error).name === "AbortError") return "cancelada";
    }
  }
  try {
    await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
    return "copiada";
  } catch {
    baixar(blob, nome);
    return "baixada";
  }
}
