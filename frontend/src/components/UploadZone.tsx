import { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { Upload, FileText, AlertCircle, CheckCircle } from 'lucide-react'
import clsx from 'clsx'

interface UploadZoneProps {
  onUpload: (file: File) => void
  isLoading?: boolean
  accept?: Record<string, string[]>
  label?: string
  sublabel?: string
}

export default function UploadZone({
  onUpload,
  isLoading = false,
  accept = {
    'application/pdf': ['.pdf'],
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
  },
  label = 'Upload your resume',
  sublabel = 'PDF or DOCX, up to 10 MB',
}: UploadZoneProps) {
  const [uploadedFile, setUploadedFile] = useState<File | null>(null)
  const [error, setError] = useState<string | null>(null)

  const onDrop = useCallback(
    (accepted: File[], rejected: { errors: { message: string }[] }[]) => {
      setError(null)
      if (rejected.length > 0) {
        setError(rejected[0].errors[0].message)
        return
      }
      if (accepted.length > 0) {
        setUploadedFile(accepted[0])
        onUpload(accepted[0])
      }
    },
    [onUpload],
  )

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept,
    maxSize: 10 * 1024 * 1024,
    multiple: false,
    disabled: isLoading,
  })

  return (
    <div
      {...getRootProps()}
      className={clsx(
        'border-2 border-dashed rounded-xl p-10 flex flex-col items-center justify-center gap-4',
        'cursor-pointer transition-colors duration-200',
        isDragActive
          ? 'border-brand-500 bg-brand-900/20'
          : 'border-gray-700 bg-gray-900/50 hover:border-gray-500 hover:bg-gray-900',
        isLoading && 'opacity-60 cursor-not-allowed',
      )}
    >
      <input {...getInputProps()} />

      {uploadedFile && !error ? (
        <>
          <CheckCircle className="w-12 h-12 text-green-400" />
          <div className="text-center">
            <p className="font-medium text-white">{uploadedFile.name}</p>
            <p className="text-sm text-gray-500">
              {(uploadedFile.size / 1024).toFixed(0)} KB
            </p>
          </div>
        </>
      ) : error ? (
        <>
          <AlertCircle className="w-12 h-12 text-red-400" />
          <p className="text-red-400 text-sm text-center">{error}</p>
        </>
      ) : (
        <>
          {isDragActive ? (
            <Upload className="w-12 h-12 text-brand-400 animate-bounce" />
          ) : (
            <FileText className="w-12 h-12 text-gray-500" />
          )}
          <div className="text-center">
            <p className="font-medium text-gray-300">{label}</p>
            <p className="text-sm text-gray-500 mt-1">{sublabel}</p>
            <p className="text-xs text-gray-600 mt-2">
              {isDragActive ? 'Drop it here' : 'Drag & drop or click to browse'}
            </p>
          </div>
        </>
      )}

      {isLoading && (
        <div className="flex items-center gap-2 text-brand-400 text-sm mt-2">
          <div className="w-4 h-4 border-2 border-brand-400 border-t-transparent rounded-full animate-spin" />
          Uploading…
        </div>
      )}
    </div>
  )
}
