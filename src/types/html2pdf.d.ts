declare module "html2pdf.js" {
  interface Html2PdfWorker {
    set(options: Record<string, unknown>): Html2PdfWorker;
    from(source: HTMLElement): Html2PdfWorker;
    save(filename?: string): Promise<unknown>;
  }

  function html2pdf(): Html2PdfWorker;

  export default html2pdf;
}
