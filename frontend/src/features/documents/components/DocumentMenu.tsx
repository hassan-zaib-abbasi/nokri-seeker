import { ActionIcon, Menu, TextInput } from '@mantine/core';
import { modals } from '@mantine/modals';
import {
  IconDots,
  IconDownload,
  IconEye,
  IconFileExport,
  IconPencil,
  IconScan,
  IconTrash,
  IconUpload,
} from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { downloadFile } from '@/shared/files/download';
import { paths } from '@/shared/routing/paths';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import {
  documentContentUrl,
  useConvert,
  useDeleteDocument,
  useRename,
  type DocumentItem,
} from '../api';

interface DocumentMenuProps {
  doc: DocumentItem;
  conversionTargets?: string[];
  onNewVersion: () => void;
  onDeleted?: () => void;
}

export const DocumentMenu = ({
  doc,
  conversionTargets = [],
  onNewVersion,
  onDeleted,
}: DocumentMenuProps) => {
  const { t } = useTranslation('documents');
  const navigate = useNavigate();
  const errorMessage = useErrorMessage();
  const rename = useRename();
  const convert = useConvert();
  const remove = useDeleteDocument();
  const filename = `${doc.name}.${doc.extension}`;

  const openRename = () => {
    let value = doc.name;
    modals.openConfirmModal({
      title: t('rename.title'),
      children: (
        <TextInput
          data-autofocus
          defaultValue={doc.name}
          onChange={(e) => {
            value = e.currentTarget.value;
          }}
        />
      ),
      labels: { confirm: t('actions.save'), cancel: t('actions.cancel') },
      onConfirm: () => {
        if (!value.trim()) return;
        rename.mutate(
          { id: doc.id, name: value },
          { onError: (error) => notifyError(errorMessage(error)) },
        );
      },
    });
  };

  const confirmDelete = (allVersions: boolean) => {
    modals.openConfirmModal({
      title: t(allVersions ? 'delete.allTitle' : 'delete.title'),
      children: t(allVersions ? 'delete.allBody' : 'delete.body', { name: doc.name }),
      labels: { confirm: t('actions.delete'), cancel: t('actions.cancel') },
      confirmProps: { color: 'red' },
      onConfirm: () => {
        remove.mutate(
          { id: doc.id, allVersions },
          {
            onSuccess: () => {
              notifySuccess(t('delete.done'));
              onDeleted?.();
            },
            onError: (error) => notifyError(errorMessage(error)),
          },
        );
      },
    });
  };

  return (
    <Menu position="bottom-end" withinPortal>
      <Menu.Target>
        <ActionIcon
          variant="subtle"
          aria-label={t('actions.more')}
          onClick={(e) => e.stopPropagation()}
        >
          <IconDots size={18} />
        </ActionIcon>
      </Menu.Target>
      <Menu.Dropdown onClick={(e) => e.stopPropagation()}>
        <Menu.Item
          leftSection={<IconEye size={16} />}
          onClick={() => void navigate(paths.document(doc.id))}
        >
          {t('actions.open')}
        </Menu.Item>
        <Menu.Item
          leftSection={<IconDownload size={16} />}
          onClick={() => {
            downloadFile(documentContentUrl(doc.id), filename, { download: true }).catch(
              (error: unknown) => notifyError(errorMessage(error)),
            );
          }}
        >
          {t('actions.download')}
        </Menu.Item>
        {doc.kind === 'cv' && (
          <Menu.Item
            leftSection={<IconScan size={16} />}
            onClick={() => void navigate(`${paths.cvStudio}?tab=ats&document=${doc.id}`)}
          >
            {t('actions.atsCheck')}
          </Menu.Item>
        )}
        <Menu.Item leftSection={<IconPencil size={16} />} onClick={openRename}>
          {t('actions.rename')}
        </Menu.Item>
        <Menu.Item leftSection={<IconUpload size={16} />} onClick={onNewVersion}>
          {t('actions.newVersion')}
        </Menu.Item>
        {conversionTargets.map((target) => (
          <Menu.Item
            key={target}
            leftSection={<IconFileExport size={16} />}
            onClick={() => {
              convert.mutate(
                { id: doc.id, target },
                {
                  onSuccess: (created) => {
                    notifySuccess(t('convert.done', { format: target.toUpperCase() }));
                    void navigate(paths.document(created.id));
                  },
                  onError: (error) => notifyError(errorMessage(error)),
                },
              );
            }}
          >
            {t('actions.convertTo', { format: target.toUpperCase() })}
          </Menu.Item>
        ))}
        <Menu.Divider />
        <Menu.Item
          color="red"
          leftSection={<IconTrash size={16} />}
          onClick={() => confirmDelete(false)}
        >
          {t('actions.deleteVersion')}
        </Menu.Item>
        <Menu.Item
          color="red"
          leftSection={<IconTrash size={16} />}
          onClick={() => confirmDelete(true)}
        >
          {t('actions.deleteAll')}
        </Menu.Item>
      </Menu.Dropdown>
    </Menu>
  );
};
