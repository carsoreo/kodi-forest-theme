# test stand-in for TMDb Helper's logo cropping
import xbmcvfs


def _saveimage(image, targetfile):
    with xbmcvfs.File(targetfile, 'wb') as f:
        image.save(f, 'PNG')


def _openimage(image, targetpath, filename):
    targetfile = targetpath + f'temp_{filename}'
    xbmcvfs.copy(image, targetfile)
    return targetfile


class ImageFunctions(object):
    save_path = '{}/'
    crop_size = (800, 310)

    def __init__(self):
        self.save_path = self.save_path.format('crop_v2')

    def crop(self, img, destination):
        try:
            if img:
                img.thumbnail(self.crop_size)
                _saveimage(img, destination)
        except Exception:
            destination = ''
        return destination
